"""nli_quantize.py [--dir DIR] : our own int8 graph of the pinned NLI model (D-196), from its fp32 ONNX graph.

The repository's own int8 graph (onnx/model_quantized.onnx) is not usable: on 29 Nov 2026 it scored a sentence
against itself as entailment .515 where fp32 gives .942, and agreed with fp32 on 64% of 200 corpus pairs. This one
quantizes only the MatMul weights, per channel (D-098 kept per channel), and keeps the 250k-token multilingual
embedding table in fp32. It is written as model-int8-matmul.onnx and is served only after evals/t2_synthetic.py shows
it keeps fp32's answers; then nli.json's model.onnx entry is pointed at it (--install), with its sha256.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
from pathlib import Path


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", type=Path, default=Path(os.environ.get("CORPUS_ROOT", "/mnt/e/nizam-data")) / "models/nli")
    ap.add_argument("--install", action="store_true", help="serve the quantized graph as model.onnx (after the proof)")
    ap.add_argument("--serve-fp32", action="store_true",
                    help="serve the fp32 graph as model.onnx (D-196: no int8 graph kept fp32's answers)")
    a = ap.parse_args()
    src, out = a.dir / "model-fp32.onnx", a.dir / "model-int8-matmul.onnx"
    info = json.loads((a.dir / "nli.json").read_text(encoding="utf-8"))
    if a.serve_fp32:
        if sha(src) != info.get("fp32_sha256"):
            raise SystemExit("the fp32 graph does not match the bundle's recorded sha256")
        repo = a.dir / "model.onnx"
        if repo.exists() and not (a.dir / "model-repo-int8.onnx").exists():
            repo.replace(a.dir / "model-repo-int8.onnx")              # the repository's int8 graph: kept, never served
        shutil.copyfile(src, repo)
        info["files"]["model.onnx"] = info["fp32_sha256"]
        info["precision"] = "fp32"
        info["quantization"] = ("none: the repository's int8 graph and three of ours (MatMul per channel, per tensor, "
                                "feed-forward only) all lost fp32's answers on 29 Nov 2026 (D-196)")
        (a.dir / "nli.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
        print("serving fp32 as", repo)
        return 0
    if a.install:
        if not out.exists():
            raise SystemExit(f"{out} does not exist: quantize first")
        repo = a.dir / "model.onnx"
        if repo.exists() and not (a.dir / "model-repo-int8.onnx").exists():
            repo.replace(a.dir / "model-repo-int8.onnx")              # kept, never served
        shutil.copyfile(out, repo)
        info["files"]["model.onnx"] = sha(repo)
        info["precision"] = "int8"
        info["quantization"] = "ours: onnxruntime quantize_dynamic, MatMul only, per channel, QInt8 (D-196)"
        (a.dir / "nli.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
        print("installed", repo, info["files"]["model.onnx"])
        return 0
    if sha(src) != info.get("fp32_sha256"):
        raise SystemExit("the fp32 graph does not match the bundle's recorded sha256")
    from onnxruntime.quantization import QuantType, quantize_dynamic
    quantize_dynamic(str(src), str(out), weight_type=QuantType.QInt8, per_channel=True,
                     op_types_to_quantize=["MatMul"])
    print(out, out.stat().st_size, sha(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
