# Kaggle GPU kernel (D-431): speech recognition for the courtroom, in Urdu, Urdu mixed with English and Pakistani English.
# Reads the 32 courtroom lines of evals/voice (our own offline voices) from the attached dataset, and takes from Hugging Face a
# seeded sample of ASLP-lab/UrduSpeech's human-corrected benchmark (CC BY 4.0, arXiv 2605.17846): real speech, clips of 30 s or less.
# Whisper models run in faster-whisper, as the courtroom service runs them. Raw transcripts and seconds are written; scoring is
# local (evals/voice/score_asr.py). Output: out/asr.jsonl, out/run.json, and the chosen model converted for the service.
import glob, json, os, random, subprocess, sys, time, traceback, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
OUT = "/kaggle/working/out"; os.makedirs(OUT, exist_ok=True); T0 = time.time()
def sh(*a): r = subprocess.run(a, capture_output=True, text=True); print(" ".join(a)[:150], r.returncode, r.stderr[-800:] if r.returncode else "", flush=True); return r.returncode
sh(sys.executable, "-m", "pip", "install", "-q", "faster-whisper", "nvidia-cublas-cu12", "nvidia-cudnn-cu12==9.*", "soundfile", "librosa")
import importlib.util, site
libs = [p for s in site.getsitepackages() + [site.getusersitepackages()] for p in glob.glob(f"{s}/nvidia/*/lib")]
if os.environ.get("NQ_ASR_CHILD") != "1":  # the loader reads LD_LIBRARY_PATH only at start
    env = dict(os.environ, NQ_ASR_CHILD="1", LD_LIBRARY_PATH=":".join(libs + [os.environ.get("LD_LIBRARY_PATH", "")]))
    sys.exit(subprocess.run([sys.executable, os.path.abspath(__file__) if "__file__" in globals() else sys.argv[0]], env=env).returncode)
import librosa, numpy as np, torch
print(torch.cuda.device_count(), torch.cuda.get_device_name(0), flush=True)
H = "https://huggingface.co/"; REV = "16dd380cfd9049a3db7f06a98e878086916bf833"; DS = H + "datasets/ASLP-lab/UrduSpeech/resolve/" + REV + "/"
def get(url, tries=4):
    for k in range(tries):
        try: return urllib.request.urlopen(url, timeout=60).read()
        except Exception as e:
            if k == tries - 1: raise
            time.sleep(2 + 3 * k)
# ---- the clips
clips = []
court = sorted(glob.glob("/kaggle/input/**/court_lines.jsonl", recursive=True))[0]
for line in open(court, encoding="utf-8"):
    r = json.loads(line); w = glob.glob(f"/kaggle/input/**/{r['id']}.wav", recursive=True)[0]
    clips.append(dict(set="court-" + r["lang"], id=r["id"], lang=r["lang"], ref=r["text"], path=w))
SPOKEN = ["INTERVIEWS", "NEWS", "PODCAST", "Podcast", "ROADSIDE", "VLOG", "YOUTUBEREVIEWS", "DRAMA", "COMEDYSHOW", "PROSES", "FILM"]
rng = random.Random(28122026)
for name, lang, want in (("Std", "ur", 110), ("CS", "ur", 110), ("EngPk", "en", 130)):
    rows = []
    for part in ("short", "long"):
        for cat in SPOKEN:
            base = f"benchmark/US-benchmark-{name}/{part}/{cat}/"
            try: text = get(DS + base + "clean_transcription.jsonl", 2).decode("utf-8")
            except Exception: continue
            for line in text.splitlines():
                try: r = json.loads(line); d = float(r["Duration_seconds"])
                except Exception: continue
                ref = (r.get("ground_truth") or "").strip()
                if ref and 1.5 <= d <= 30: rows.append(dict(set=name, id=r["Audio_Clip"], lang=lang, ref=ref, url=base + "audio/" + urllib.parse.quote(r["Audio_Clip"]), secs=d, cat=cat))
    rng.shuffle(rows); per = {}; pick = []
    cap = max(8, want // 7)  # no one kind of programme fills the sample
    for r in rows:
        if len(pick) < want and per.get(r["cat"], 0) < cap: per[r["cat"]] = per.get(r["cat"], 0) + 1; pick.append(r)
    for r in rows:
        if len(pick) >= want: break
        if r not in pick: pick.append(r)
    print(name, len(rows), "->", len(pick), per, flush=True); clips += pick
os.makedirs("/tmp/a", exist_ok=True)
def fetch(i):
    c = clips[i]
    if "url" in c:
        try: c["path"] = f"/tmp/a/{i}.wav"; open(c["path"], "wb").write(get(DS + c.pop("url")))
        except Exception as e: c["path"] = None; print("missing", c["id"], repr(e)[:120], flush=True)
with ThreadPoolExecutor(12) as pool: list(pool.map(fetch, range(len(clips))))
good = []
for c in clips:
    try: c["audio"] = librosa.load(c["path"], sr=16000, mono=True)[0].astype(np.float32); c["secs"] = len(c["audio"]) / 16000; good.append(c)
    except Exception as e: print("unreadable", c["id"], repr(e)[:120], flush=True)
clips = good; print("clips", len(clips), "minutes", round(sum(c["secs"] for c in clips) / 60, 1), "ready at", round(time.time() - T0), flush=True)
rows_out = open(f"{OUT}/asr.jsonl", "w", encoding="utf-8"); run = {"models": {}, "clips": len(clips)}
def put(model, mode, c, text, sec, **more): rows_out.write(json.dumps(dict(model=model, mode=mode, set=c["set"], id=c["id"], ref=c["ref"], hyp=text, sec=round(sec, 3), secs=round(c["secs"], 2), **more), ensure_ascii=False) + "\n")
PROMPT = {"en": "My Lord, objection: leading, hearsay, speculation. Section 161, section 342, Qanun-e-Shahadat, the accused, Ahmed Khan, Bilal Hussain, Sana Tariq, call data, recovery memo, identification parade.",
          "ur": "جناب والا، اعتراض ہے۔ ملزم، گواہ، دفعہ 161، دفعہ 342، قانون شہادت، شناخت پریڈ، برآمدگی، شک کا فائدہ، بریت، objection، my Lord، CCTV، CDR"}
from faster_whisper import WhisperModel
def whisper(name, source, compute="float16"):
    t = time.time(); m = WhisperModel(source, device="cuda", compute_type=compute); load = time.time() - t
    def one(c, lang, beam, prompt=None):
        t = time.time(); segs, _ = m.transcribe(c["audio"], language=lang, beam_size=beam, vad_filter=False, condition_on_previous_text=False, without_timestamps=True, initial_prompt=prompt)
        return " ".join(s.text.strip() for s in segs), time.time() - t
    one(clips[0], "en", 1)
    for c in clips:
        text, s = one(c, c["lang"], 1); put(name, "told", c, text, s)
        t = time.time(); _, _, probs = m.detect_language(c["audio"]); p = dict(probs)
        ur = p.get("ur", 0) + p.get("hi", 0) + p.get("pa", 0) + p.get("sd", 0); lang = "ur" if ur >= p.get("en", 0) else "en"; dt = time.time() - t
        if lang != c["lang"]: text, s = one(c, lang, 1)
        put(name, "heard", c, text, s + dt, lang=lang, p_ur=round(ur, 3), p_en=round(p.get("en", 0), 3))
        text, s = one(c, c["lang"], 1, PROMPT[c["lang"]]); put(name, "prompt", c, text, s)
        if name not in ("base", "small"): text, s = one(c, c["lang"], 5); put(name, "beam5", c, text, s)
    run["models"][name] = {"load": round(load, 1), "done_at": round(time.time() - T0), "gpu_gb": round(int(subprocess.run("nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i 0", shell=True, capture_output=True, text=True).stdout.split()[0]) / 1024, 2)}
    print(name, run["models"][name], flush=True); rows_out.flush(); del m
def attempt(f, *a, **k):
    try: f(*a, **k)
    except Exception: print("FAILED", a[:1], traceback.format_exc()[-1500:], flush=True); run["models"][str(a[0])] = {"error": traceback.format_exc()[-300:]}
for n, s in (("base", "base"), ("small", "small"), ("turbo", "large-v3-turbo"), ("large-v3", "large-v3")): attempt(whisper, n, s)
if sh("ct2-transformers-converter", "--model", "Hami23/hamnawa-ears-urdu-v4", "--output_dir", f"{OUT}/hamnawa-ct2", "--quantization", "float16", "--force", "--copy_files", "tokenizer.json", "preprocessor_config.json") != 0:
    sh("ct2-transformers-converter", "--model", "Hami23/hamnawa-ears-urdu-v4", "--output_dir", f"{OUT}/hamnawa-ct2", "--quantization", "float16", "--force")
if os.path.exists(f"{OUT}/hamnawa-ct2/model.bin"): attempt(whisper, "hamnawa", f"{OUT}/hamnawa-ct2")
def seamless(name):
    from transformers import AutoProcessor, SeamlessM4Tv2ForSpeechToText
    p = AutoProcessor.from_pretrained("facebook/seamless-m4t-v2-large"); m = SeamlessM4Tv2ForSpeechToText.from_pretrained("facebook/seamless-m4t-v2-large", torch_dtype=torch.float16).cuda()
    for c in clips:
        t = time.time(); x = p(audios=c["audio"], sampling_rate=16000, return_tensors="pt").to("cuda"); x["input_features"] = x["input_features"].half()
        with torch.no_grad(): y = m.generate(**x, tgt_lang={"ur": "urd", "en": "eng"}[c["lang"]])
        put(name, "told", c, p.decode(y[0].tolist(), skip_special_tokens=True), time.time() - t)
    run["models"][name] = {"done_at": round(time.time() - T0)}; print(name, "done", flush=True)
attempt(seamless, "seamless-v2")
def qwen(name, source):
    if importlib.util.find_spec("qwen_asr") is None: sh(sys.executable, "-m", "pip", "install", "-q", "qwen-asr")
    from qwen_asr import Qwen3ASRModel
    m = Qwen3ASRModel.from_pretrained(source, dtype=torch.float16, device_map="cuda:0", max_new_tokens=300)
    for c in clips:
        t = time.time(); r = m.transcribe(audio=(c["audio"], 16000), language="English" if c["lang"] == "en" else None); put(name, "told", c, r[0].text, time.time() - t)
    run["models"][name] = {"done_at": round(time.time() - T0)}; print(name, "done", flush=True)
attempt(qwen, "qwen3-0.6b-urdu", "zaltahir/qwen3-asr-0.6b-urdu")
attempt(qwen, "qwen3-1.7b", "Qwen/Qwen3-ASR-1.7B")
rows_out.close(); run["seconds"] = round(time.time() - T0); json.dump(run, open(f"{OUT}/run.json", "w"), indent=1); print(json.dumps(run), flush=True)
