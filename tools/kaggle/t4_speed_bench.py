"""Two speed-ups for the T4 pair, measured in one private Kaggle session that serves nothing and ends by itself (D-444).

    python t4_speed_bench.py --kernel <user>/nq-t4-speed --writer-prompts P.json --pairs PAIRS.json [--launch]

1. The writer. llama.cpp overlaps two cards while it reads a prompt (pipeline parallelism) only when no tensor override is
   given (src/llama-context.cpp at the pinned commit: `!model.has_tensor_overrides()`), and the live server gives one,
   `-ot per_layer_token_embd=CPU`, for a tensor llama.cpp puts in host memory anyway (it is an input tensor, and
   llama-model.cpp keeps the input layer on the CPU). "pipe" is the serving command without it. The micro-batch stays 512,
   so the text should be identical; the benchmark compares it. D-394 ran the same change under "ple-gpu" while every read
   waited for the disk (D-397), which would have hidden the gain.
2. The reranker (rerank_packing.py), after the writer's server has stopped, one copy on each card.
It also keeps the built llama-server as llama-server-t4.tgz: building it takes about 39 minutes of every live session.

The live launcher is imported, never changed: this file edits only its own copy of the job.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from rerank_packing import WAYS  # noqa: E402

LIVE = ROOT / "ml" / "courtroom_corpus" / "kaggle" / "live_backend"
CONFIGS = ("default", "pipe", "pipe-8k", "pipe-nohost", "default")
BUNDLES = Path("/mnt/e/nizam-data/models") if Path("/mnt/e/nizam-data/models").exists() else Path("E:/nizam-data/models")

KEEP = r'''
        import tarfile, traceback
        try:
            with tarfile.open("/kaggle/working/llama-server-t4.tgz", "w:gz") as tar:
                tar.add("/kaggle/tmp/llama.cpp/build/bin", "bin")
            print("NQ_STAGE=server_kept", flush=True)
        except Exception:
            traceback.print_exc()
'''
RERANK = r'''
        import glob
        print("NQ_STAGE=rerank_bench", flush=True)
        sh(sys.executable + " -m pip install -q transformers==4.51.3 accelerate==1.6.0 bitsandbytes")
        svc = pathlib.Path("/kaggle/tmp/svc")
        (svc / "nizam" / "inference").mkdir(parents=True, exist_ok=True)
        (svc / "nizam" / "__init__.py").write_text(""); (svc / "nizam" / "inference" / "__init__.py").write_text("")
        (svc / "nizam" / "inference" / "gpu_service.py").write_text(@SERVICE@, encoding="utf-8")
        (svc / "rerank_packing.py").write_text(@PACKING@, encoding="utf-8")
        (svc / "bundle").mkdir(exist_ok=True)
        (svc / "bundle" / "reranker.json").write_text(json.dumps(@BUNDLE@))
        put = glob.glob("/kaggle/input/**/pairs.json", recursive=True)           # a private dataset, when they are many
        pairs = json.loads(open(put[0], encoding="utf-8").read() if put else zlib.decompress(base64.b64decode("@PAIRS@")).decode("utf-8"))
        # in its own process: the line above replaces the huggingface_hub this one may already have loaded (31 Dec: the
        # first run failed here, "cannot import name XetAuthorizationError")
        subprocess.run([sys.executable, "-c", "import sys; from huggingface_hub import snapshot_download as d; "
                        "d(sys.argv[1], revision=sys.argv[2])", @BUNDLE@["model"], @BUNDLE@["revision"]], check=True)
        jobs = []
        for card in (0, 1):
            (svc / f"pairs{card}.json").write_text(json.dumps(pairs[card::2]), encoding="utf-8")
            jobs.append(subprocess.Popen([sys.executable, str(svc / "rerank_packing.py"), str(svc / f"pairs{card}.json"), str(svc / "bundle"),
                                          str(card), f"/kaggle/working/rerank{card}.jsonl", "@WAYS@"], cwd=str(svc), env=dict(os.environ, PYTHONPATH=str(svc))))
        print("NQ_RERANK_EXIT=" + json.dumps([j.wait() for j in jobs]), flush=True)
        print("NQ_STAGE=all_done", flush=True)
        sys.exit(0)
'''


def once(text: str, old: str, new: str) -> str:
    """replace one passage of the live job; if the launcher has changed so that it is not there once, stop"""
    if text.count(old) != 1:
        raise SystemExit(f"the live launcher has changed: {old[:60]!r} appears {text.count(old)} times")
    return text.replace(old, new)


def pack(obj) -> str:
    return base64.b64encode(zlib.compress(json.dumps(obj, ensure_ascii=False).encode("utf-8"), 9)).decode()


# the reranker's half alone: no server to build. It also tries the llama-server an earlier session kept, if attached
ALONE = r'''import base64, glob, json, os, pathlib, subprocess, sys, zlib
def sh(c):
    print(subprocess.run(c, shell=True, capture_output=True, text=True).stdout[-1500:], flush=True)
if True:
    if True:
        os.makedirs("/kaggle/tmp/kept", exist_ok=True)
        for kept in glob.glob("/kaggle/input/**/llama-server-t4.tgz", recursive=True)[:1]:
            if os.path.isfile(kept):
                subprocess.run(["tar", "xzf", kept, "-C", "/kaggle/tmp/kept"], check=False)
        for kept in glob.glob("/kaggle/input/**/bin/llama-server", recursive=True)[:1]:      # a dataset's archives arrive opened
            subprocess.run(["cp", "-rL", os.path.dirname(kept), "/kaggle/tmp/kept/"], check=False)
            subprocess.run("chmod +x /kaggle/tmp/kept/bin/llama-server", shell=True)
        if os.path.isfile("/kaggle/tmp/kept/bin/llama-server"):
            r = subprocess.run(["/kaggle/tmp/kept/bin/llama-server", "--list-devices"], capture_output=True, text=True,
                               env=dict(os.environ, LD_LIBRARY_PATH="/kaggle/tmp/kept/bin:" + os.environ.get("LD_LIBRARY_PATH", "")))
            print("NQ_KEPT_SERVER=" + json.dumps([r.returncode, (r.stdout + r.stderr)[-600:]]), flush=True)
'''


def filled(source: str, pairs: list[dict], ways: str = WAYS) -> str:
    bundle = json.loads((BUNDLES / "reranker-gpu-nf4" / "reranker.json").read_text(encoding="utf-8"))
    return (source.replace("@SERVICE@", repr((ROOT / "nizam" / "inference" / "gpu_service.py").read_text(encoding="utf-8")))
                  .replace("@PACKING@", repr((HERE / "rerank_packing.py").read_text(encoding="utf-8")))
                  .replace("@BUNDLE@", repr(bundle)).replace("@WAYS@", ways).replace("@PAIRS@", pack(pairs)))


def job(writer_prompts: str, pairs: list[dict]) -> str:
    sys.path[:0] = [str(LIVE)]
    import launch_live_qwen4 as live
    source = live.JOB
    source = once(source, '"lazyoff": "", "lazy-auto": "",\n',
                  '"lazyoff": "", "lazy-auto": "",\n        "pipe": "", "pipe-8k": " -b 8192 -ub 512", "pipe-nohost": " --no-host",\n')
    source = once(source, 'if parse_cfg(cfg)[1] == "ple-gpu":', 'if parse_cfg(cfg)[1] == "ple-gpu" or parse_cfg(cfg)[1].startswith("pipe"):')
    source = once(source, '        print("NQ_STAGE=bench_done", flush=True)\n        sys.exit(0)\n',
                  '        print("NQ_STAGE=bench_done", flush=True)\n' + KEEP + RERANK)
    kept = live.JOB, live.TECH_NAMES, live.BENCH_PROMPTS, live.BENCH_CONFIGS, live.BENCH_ONLY
    try:
        live.JOB, live.TECH_NAMES = source, live.TECH_NAMES + ("pipe", "pipe-8k", "pipe-nohost")
        live.BENCH_PROMPTS, live.BENCH_CONFIGS, live.BENCH_ONLY = writer_prompts, ",".join(CONFIGS), True
        out = live.job_source("a benchmark serves nothing, so no token is kept")
    finally:
        live.JOB, live.TECH_NAMES, live.BENCH_PROMPTS, live.BENCH_CONFIGS, live.BENCH_ONLY = kept
    return filled(out, pairs)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--kernel", required=True)
    ap.add_argument("--writer-prompts", help="needed unless --rerank-only")
    ap.add_argument("--rerank-only", action="store_true")
    ap.add_argument("--kept-server", help="with --rerank-only: a kernel of the account whose output holds llama-server-t4.tgz (Kaggle "
                    "refused one of an ended session on 31 Dec; the same file in --pairs-dataset is found too)")
    ap.add_argument("--pairs", help='[{"id", "q", "texts": [the reranker\'s user turn, ...]}]')
    ap.add_argument("--pairs-dataset", help="with --rerank-only: a private dataset of the account that holds pairs.json, in place of --pairs")
    ap.add_argument("--ways", default=WAYS, help="with --rerank-only: the ways to time, see rerank_packing.py")
    ap.add_argument("--lora-dataset", default="nizam-writer-lora", help="the account's private dataset that holds the writer's adapter")
    ap.add_argument("--timeout-seconds", type=int, default=4 * 3600)
    ap.add_argument("--build", type=Path, required=True, help="a folder outside the repository for the generated job")
    ap.add_argument("--launch", action="store_true")
    a = ap.parse_args()
    if not a.pairs and not (a.rerank_only and a.pairs_dataset):
        ap.error("--pairs is needed, or --pairs-dataset with --rerank-only")
    pairs = json.loads(Path(a.pairs).read_text(encoding="utf-8")) if a.pairs else []
    if not a.rerank_only and not a.writer_prompts:
        ap.error("--writer-prompts is needed unless --rerank-only")
    source = filled(ALONE + RERANK, pairs, a.ways) if a.rerank_only else job(a.writer_prompts, pairs)
    compile(source, "run_job.py", "exec")
    shutil.rmtree(a.build / "t4_speed_job", ignore_errors=True)
    folder = a.build / "t4_speed_job"
    folder.mkdir(parents=True)
    (folder / "run_job.py").write_text(source, encoding="utf-8")
    sys.path[:0] = [str(LIVE)]
    import launch_live_qwen4 as live
    (folder / "kernel-metadata.json").write_text(json.dumps({
        "id": a.kernel, "title": a.kernel.rsplit("/", 1)[-1], "code_file": "run_job.py", "language": "python",
        "kernel_type": "script", "is_private": True, "enable_gpu": True, "enable_internet": True,
        "dataset_sources": [x for x in (a.pairs_dataset,) if x] if a.rerank_only else [f"{a.kernel.split('/', 1)[0]}/{a.lora_dataset}"], "competition_sources": [],
        "kernel_sources": [a.kept_server] if a.rerank_only and a.kept_server else [],
        "model_sources": []}, indent=2), encoding="utf-8")
    print(f"job written: {folder} ({len(source) // 1024} KB)")
    if a.launch:
        print(live.kaggle("kernels", "push", "-p", str(folder), "-t", str(a.timeout_seconds), "--accelerator", "NvidiaTeslaT4").strip())


if __name__ == "__main__":
    main()
