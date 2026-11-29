# Kaggle kernel (D-203): can the writer run on Kaggle's 2x T4 with our structured output, and how fast?
# Pushed by `tools/kaggle/kg.sh smokepush NAME DATASET gen_smoke_kernel.py`; DATASET holds prompts.json from
# tools/kaggle/gen_smoke_export.py (real packets, statute text, invented questions).
#
#   1. build llama.cpp's llama-server with CUDA for the T4 (sm_75), recording its commit;
#   2. fetch the pinned 4-bit build (ggml-org/Qwen3.8-27B-GGUF, Q4_K_M) and serve it across both GPUs, thinking off;
#   3. send every prompt exactly as nizam.generation.providers.openai_compat does: messages, the inlined json_schema
#      response_format, temperature 0, chat_template_kwargs {enable_thinking: false}; no tools;
#   4. write out/results.json: per prompt the raw reply, finish reason, token counts, seconds, tokens/s; the served
#      model id, peak GPU memory, the llama.cpp commit. Grading is done locally, through the real T0, renderer and T1.
import glob
import json
import os
import subprocess
import time
import traceback
import urllib.request

OUT = "/kaggle/working/out"
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, "run.log"), "a")
REPO, FILE, REV = "ggml-org/Qwen3.8-27B-GGUF", "Qwen3.8-27B-Q4_K_M.gguf", "c1869413dece09109e55b7dcc2c77ef382b0d0bd"
ALIAS = "qwen3.8-27b-q4km"
CTX = 32768
res = {"stages": {}}


def say(*a):
    m = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a)
    print(m, flush=True)
    LOG.write(m + "\n")
    LOG.flush()


def sh(cmd, **kw):
    say("$", cmd[:200])
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, **kw)


def save():
    json.dump(res, open(os.path.join(OUT, "results.json"), "w"), ensure_ascii=False, indent=1)


def stage(name, fn):
    t = time.time()
    try:
        out = fn()
        res["stages"][name] = dict(ok=True, seconds=round(time.time() - t, 1))
        return out
    except Exception as e:                                         # noqa: BLE001
        res["stages"][name] = dict(ok=False, seconds=round(time.time() - t, 1), error=repr(e),
                                   trace=traceback.format_exc()[-3000:])
        say("FAILED", name, repr(e))
        save()
        raise


def gpu_mem():
    r = sh("nvidia-smi --query-gpu=index,name,memory.used,memory.total --format=csv,noheader")
    return r.stdout.strip().splitlines()


LLAMA_CPP = "f6d944f6d5d3fd08e21414811d592a68d1f2c558"   # run 2 built this commit and served Qwen3.8 (D-203)


def build():
    r = sh("git clone https://github.com/ggml-org/llama.cpp /kaggle/tmp/llama.cpp && "
           f"git -C /kaggle/tmp/llama.cpp checkout -q {LLAMA_CPP}")
    assert r.returncode == 0, r.stderr[-2000:]
    res["llama_cpp_commit"] = sh("git -C /kaggle/tmp/llama.cpp rev-parse HEAD").stdout.strip()
    say(sh("which nvcc; nvcc --version | tail -n 2; ls /usr/local/cuda/lib64/stubs 2>&1 | head").stdout)
    # Kaggle's image has the CUDA toolkit but no linkable driver library: llama.cpp links it only for its virtual
    # memory management (VMM), so that is switched off, and the toolkit's link stubs are on the library path
    flags = ("-DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=75 -DGGML_CUDA_NO_VMM=ON -DLLAMA_CURL=OFF "
             "-DCMAKE_BUILD_TYPE=Release -DCMAKE_LIBRARY_PATH=/usr/local/cuda/lib64/stubs")
    r = sh(f"cd /kaggle/tmp/llama.cpp && cmake -B build {flags} 2>&1 | tail -n 25")
    say(r.stdout[-2500:])
    r = sh("cd /kaggle/tmp/llama.cpp && cmake --build build -j 4 --target llama-server 2>&1 | tail -n 15")
    say(r.stdout[-2500:])
    assert os.path.exists("/kaggle/tmp/llama.cpp/build/bin/llama-server"), "llama-server did not build"


def fetch():
    sh("pip install -q 'huggingface_hub>=0.25'")
    from huggingface_hub import hf_hub_download
    p = hf_hub_download(REPO, FILE, revision=REV, local_dir="/kaggle/tmp/model")
    res["model_file"] = dict(repo=REPO, file=FILE, revision=REV, bytes=os.path.getsize(p))
    return p


def serve(path):
    base = (f"/kaggle/tmp/llama.cpp/build/bin/llama-server -m {path} --alias {ALIAS} -ngl 999 --split-mode layer "
            f"-c {CTX} -np 1 --host 127.0.0.1 --port 8080 --jinja")
    for extra in (" --chat-template-kwargs '{\"enable_thinking\": false}'", ""):
        proc = subprocess.Popen(base + extra, shell=True, stdout=open(OUT + "/server.log", "a"),
                                stderr=subprocess.STDOUT)
        for _ in range(180):                                       # up to 15 minutes to load
            time.sleep(5)
            if proc.poll() is not None:
                break
            try:
                with urllib.request.urlopen("http://127.0.0.1:8080/health", timeout=5) as r:
                    if r.status == 200:
                        res["server_flags"] = extra.strip() or "(none)"
                        return proc
            except Exception:                                      # noqa: BLE001
                pass
        if proc.poll() is None:
            proc.kill()
        say("server did not come up with flags:", extra or "(none)")
    raise RuntimeError("llama-server never became healthy (see server.log)")


def post(body, timeout=1800):
    req = urllib.request.Request("http://127.0.0.1:8080/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def run_prompts():
    prompts = json.load(open(glob.glob("/kaggle/input/**/prompts.json", recursive=True)[0], encoding="utf-8"))
    with urllib.request.urlopen("http://127.0.0.1:8080/v1/models", timeout=30) as r:
        res["served_models"] = [m.get("id") for m in json.load(r).get("data", [])]
    res["replies"] = []
    for p in prompts:
        body = {"model": ALIAS, "messages": p["messages"], "max_tokens": 2000, "temperature": 0.0,
                "response_format": {"type": "json_schema",
                                    "json_schema": {"name": "draft", "schema": p["json_schema"], "strict": True}},
                "chat_template_kwargs": {"enable_thinking": False}}
        t = time.time()
        try:
            d = post(body)
            ch = d["choices"][0]
            usage = d.get("usage") or {}
            secs = round(time.time() - t, 1)
            res["replies"].append(dict(request_id=p["request_id"], seconds=secs, finish=ch.get("finish_reason"),
                                       model=d.get("model"), usage=usage, timings=d.get("timings"),
                                       text=(ch.get("message") or {}).get("content") or "",
                                       reasoning=(ch.get("message") or {}).get("reasoning_content")))
            say(p["request_id"], secs, "s", usage, ch.get("finish_reason"))
        except Exception as e:                                     # noqa: BLE001
            res["replies"].append(dict(request_id=p["request_id"], error=repr(e), seconds=round(time.time() - t, 1)))
            say(p["request_id"], "ERROR", repr(e))
        res["gpu_after"] = gpu_mem()
        save()


res["gpus"] = gpu_mem()
say("GPUs", res["gpus"])
stage("build", build)
path = stage("fetch", fetch)
proc = stage("serve", lambda: serve(path))
res["gpu_loaded"] = gpu_mem()
stage("prompts", run_prompts)
save()
say("done")
