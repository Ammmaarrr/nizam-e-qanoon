"""The NLI model (D-196; docs/05 §7 T2): the shared inference worker's third job. It scores (premise, hypothesis)
pairs as entailment / neutral / contradiction probabilities. nizam.generation.t2 asks whether a cited text supports
a claim. A probability is a FILTER, never proof (docs/05 §7): T2 rejects what it cannot support; it does not certify.

    nli = OnnxNLI()                                       # <CORPUS_ROOT>/models/nli, or NIZAM_NLI_DIR
    nli.probabilities([(premise, hypothesis), ...])       # -> [(p_entail, p_neutral, p_contradiction), ...]

The bundle (tools/nli_bundle.py) is the repository's own int8 ONNX graph of a pinned multilingual model, its
tokenizer.json and nli.json {model, revision, labels, max_tokens, files: {name: sha256}}. Load refuses a bundle whose
files do not hash to the recorded sha256, or whose labels are not entailment, neutral, contradiction in that order:
a different model or a swapped file never scores silently. Only onnxruntime, tokenizers and numpy, as the encoder and
reranker (no torch). The pair is tokenised (premise, hypothesis) with the model's own post-processor, the premise
truncated first: T2 windows a long premise itself, so truncation is the last resort, never the plan.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
from dataclasses import dataclass
from pathlib import Path

LABELS = ("entailment", "neutral", "contradiction")
_LOCK = threading.Lock()
_CACHE: dict = {}


@dataclass(frozen=True)
class NLIInfo:
    model: str
    revision: str
    max_tokens: int
    precision: str

    @property
    def key(self) -> str:
        return f"{self.model}@{self.revision}@{self.precision}"


def _root() -> Path:
    return Path(os.environ.get("CORPUS_ROOT", "/mnt/e/nizam-data")) / "models"


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


class OnnxNLI:
    def __init__(self, directory: Path | None = None, model_file: str = "model.onnx", verify: bool = True):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer
        d = Path(directory or os.environ.get("NIZAM_NLI_DIR") or _root() / "nli")
        cfg = json.loads((d / "nli.json").read_text(encoding="utf-8"))
        if tuple(cfg.get("labels") or ()) != LABELS:
            raise ValueError(f"NLI labels {cfg.get('labels')} are not {LABELS}")
        if verify:
            want = dict(cfg.get("files") or {})
            if model_file != "model.onnx":
                # the served graph is model.onnx; the fp32 graph is checked against its own recorded hash; any other
                # file is a candidate under evaluation (tools/nli_quantize.py) and carries no recorded hash yet
                want = {k: v for k, v in want.items() if k != "model.onnx"}
                if model_file == "model-fp32.onnx" and cfg.get("fp32_sha256"):
                    want[model_file] = cfg["fp32_sha256"]
            for name, sha in want.items():
                if _sha256(d / name) != sha:
                    raise ValueError(f"{name} does not match the bundle's recorded sha256")
        precision = {"model.onnx": cfg.get("precision", "int8"), "model-fp32.onnx": "fp32"}.get(
            model_file, f"candidate:{model_file}")
        self.info = NLIInfo(cfg["model"], cfg["revision"], int(cfg["max_tokens"]), precision)
        self._np = np
        self.tok = Tokenizer.from_file(str(d / "tokenizer.json"))
        self.tok.no_padding()
        self.tok.enable_truncation(self.info.max_tokens, strategy="only_first")
        self._pad = next((i for i in (self.tok.token_to_id(t) for t in ("[PAD]", "<pad>")) if i is not None), 0)
        so = ort.SessionOptions()
        so.intra_op_num_threads = int(os.environ.get("NIZAM_NLI_THREADS", "4"))
        so.inter_op_num_threads = 1
        self.sess = ort.InferenceSession(str(d / model_file), so, providers=["CPUExecutionProvider"])
        self._inputs = {i.name for i in self.sess.get_inputs()}

    def tokens(self, text: str) -> int:
        return len(self.tok.encode(text, add_special_tokens=False).ids)

    def probabilities(self, pairs: list[tuple[str, str]], batch: int = 8) -> list[tuple[float, float, float]]:
        np = self._np
        enc = [self.tok.encode(p, h).ids for p, h in pairs]
        order = sorted(range(len(enc)), key=lambda i: len(enc[i]))
        out: list = [None] * len(enc)
        for s in range(0, len(order), batch):
            idx = order[s:s + batch]
            n = max(len(enc[i]) for i in idx)
            ids = np.full((len(idx), n), self._pad, dtype=np.int64)
            mask = np.zeros((len(idx), n), dtype=np.int64)
            for r, i in enumerate(idx):
                ids[r, :len(enc[i])], mask[r, :len(enc[i])] = enc[i], 1
            feeds = {"input_ids": ids, "attention_mask": mask}
            if "token_type_ids" in self._inputs:
                feeds["token_type_ids"] = np.zeros_like(ids)
            logits = np.asarray(self.sess.run(None, feeds)[0], dtype=np.float64).reshape(len(idx), 3)
            if not np.isfinite(logits).all():
                raise ValueError("the NLI model produced a non-finite logit")
            z = np.exp(logits - logits.max(axis=1, keepdims=True))
            p = z / z.sum(axis=1, keepdims=True)
            for r, i in enumerate(idx):
                out[i] = (float(p[r, 0]), float(p[r, 1]), float(p[r, 2]))
        return out


def nli() -> OnnxNLI:
    """the process's NLI model, loaded once"""
    with _LOCK:
        if "cpu" not in _CACHE:
            _CACHE["cpu"] = OnnxNLI()
        return _CACHE["cpu"]
