"""nli_bundle.py [--out DIR] [--with-fp32] : the T2 NLI bundle (D-196), downloaded at its pinned revision.

Writes DIR (default <CORPUS_ROOT>/models/nli): model.onnx (the repository's own int8 graph), tokenizer.json,
config.json, LICENSE, and nli.json {model, revision, labels, max_tokens, files: {name: sha256}}. --with-fp32 also
fetches the full-precision graph as model-fp32.onnx, for the int8-against-fp32 proof (tools/nli_proof.py), never
served. Every file is fetched from the pinned commit, never a branch, and its sha256 recorded; a size that differs
from the repository's listing is refused.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import urllib.request
from pathlib import Path

MODEL = "MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7"
REVISION = "b5113eb38ab63efdd7f280f8c144ea8b13f978ce"          # pinned 29 Nov 2026 (MIT; Urdu in its XNLI table)
FILES = {"model.onnx": "onnx/model_quantized.onnx", "tokenizer.json": "tokenizer.json", "config.json": "config.json",
         "LICENSE": "LICENSE"}
FP32 = {"model-fp32.onnx": "onnx/model.onnx"}


def listing() -> dict:
    with urllib.request.urlopen(f"https://huggingface.co/api/models/{MODEL}/revision/{REVISION}?blobs=true",
                                timeout=60) as r:
        return {s["rfilename"]: s.get("size") for s in json.load(r)["siblings"]}


def fetch(remote: str, dest: Path, size: int | None) -> str:
    url = f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{remote}"
    h = hashlib.sha256()
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(url, timeout=120) as r, open(tmp, "wb") as f:
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            h.update(b)
            f.write(b)
    if size is not None and tmp.stat().st_size != size:
        tmp.unlink()
        raise SystemExit(f"{remote}: {tmp.stat().st_size} bytes, the listing says {size}")
    tmp.replace(dest)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path(os.environ.get("CORPUS_ROOT", "/mnt/e/nizam-data")) / "models/nli")
    ap.add_argument("--with-fp32", action="store_true")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    sizes = listing()
    want = dict(FILES, **(FP32 if a.with_fp32 else {}))
    shas = {}
    for name, remote in want.items():
        if remote not in sizes:
            raise SystemExit(f"{remote} is not in {MODEL}@{REVISION}")
        print(f"fetching {remote} ({sizes[remote]} bytes)", flush=True)
        shas[name] = fetch(remote, a.out / name, sizes[remote])
    cfg = json.loads((a.out / "config.json").read_text(encoding="utf-8"))
    labels = [cfg["id2label"][str(i)] for i in range(len(cfg["id2label"]))]
    if labels != ["entailment", "neutral", "contradiction"]:
        raise SystemExit(f"unexpected labels {labels}")
    info = dict(model=MODEL, revision=REVISION, labels=labels, max_tokens=int(cfg.get("max_position_embeddings", 512)),
                precision="int8", files={k: v for k, v in shas.items() if k != "model-fp32.onnx"},
                fp32_sha256=shas.get("model-fp32.onnx"))
    (a.out / "nli.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    print(json.dumps(info, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
