"""Measures speech the same way whoever or whatever made it (D-434). Runs on Kaggle's CPU or GPU.

  accent    P(South Asia), tiantiaf/wavlm-large-narrow-accent       words   Whisper word error rate against the line
  natural   UTMOS22 strong (1 to 5)                                 pitch   spread in semitones; pace; pauses
The human target is a sample of ASLP-lab/UrduSpeech's Pakistani English and Urdu (CC BY 4.0), measured, never imitated.
Reads every out/**/made.jsonl under /kaggle/input (a design or a render run attached as a source), or audio.jsonl with a file
for each row. Options, in __HOURS__: "human" to measure the human sample too. Output: scores.jsonl.
"""
import glob, json, os, re, subprocess, sys, time, traceback, urllib.parse, urllib.request
OUT = "/kaggle/working"; T0 = time.time(); ASK = "__HOURS__".split()
def log(*a): print(f"{time.time() - T0:7.0f}", *a, flush=True)
def sh(*a):
    r = subprocess.run(a, capture_output=True, text=True); log(" ".join(a)[-120:], r.returncode, r.stderr[-1500:] if r.returncode else ""); return r.returncode
sh(sys.executable, "-m", "pip", "install", "-q", "transformers==4.51.3", "faster-whisper", "librosa", "soundfile", "huggingface_hub<1")
for t in glob.glob("/kaggle/input/**/*.tar", recursive=True): os.makedirs("/tmp/in", exist_ok=True); sh("tar", "xf", t, "-C", "/tmp/in")
def inputs(pattern): return sorted(glob.glob(f"/kaggle/input/**/{pattern}", recursive=True) + glob.glob(f"/tmp/in/**/{pattern}", recursive=True))
import numpy as np, soundfile as sf, librosa, torch
CUDA = torch.cuda.is_available(); DEV = "cuda" if CUDA else "cpu"; log("torch", torch.__version__, DEV, os.cpu_count(), "cores")

from faster_whisper import WhisperModel
EARS = WhisperModel("large-v3" if CUDA else "small", device=DEV, compute_type="float16" if CUDA else "int8")
sh("git", "clone", "-q", "https://github.com/tiantiaf0627/vox-profile-release", "/tmp/vox"); sys.path.insert(0, "/tmp/vox"); sh(sys.executable, "-m", "pip", "install", "-q", "loralib", "speechbrain")
ACCENT = MOS = None
ACCENTS = ['East Asia', 'English', 'Germanic', 'Irish', 'North America', 'Northern Irish', 'Oceania', 'Other', 'Romance', 'Scottish', 'Semitic', 'Slavic', 'South African', 'Southeast Asia', 'South Asia', 'Welsh']
try:
    from src.model.accent.wavlm_accent import WavLMWrapper
    ACCENT = WavLMWrapper.from_pretrained("tiantiaf/wavlm-large-narrow-accent").to(DEV).eval()
except Exception: traceback.print_exc()
try: MOS = torch.hub.load("tarepan/SpeechMOS:v1.2.0", "utmos22_strong", trust_repo=True).to(DEV)
except Exception: traceback.print_exc()
def words(t): return re.findall(r"[^\W_]+(?:'[^\W_]+)?", t.lower())
def wer(ref, hyp):
    a, b = words(ref), words(hyp); d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, d[0] = d[0], i
        for j, y in enumerate(b, 1): prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (x != y))
    return d[-1] / max(1, len(a))
def measure(path, lang, ref):
    y, _ = librosa.load(path, sr=16000, mono=True); r = dict(seconds=len(y) / 16000)
    f0, voiced, _ = librosa.pyin(y, fmin=60, fmax=420, sr=16000, frame_length=1024); f = f0[voiced & np.isfinite(f0)]
    if len(f) > 10:
        st = 12 * np.log2(f / np.median(f)); r.update(pitch=float(np.median(f)), spread=float(np.std(st)), reach=float(np.percentile(st, 95) - np.percentile(st, 5)))
    rms = librosa.feature.rms(y=y, frame_length=640, hop_length=320)[0]; db = 20 * np.log10(rms + 1e-6); quiet = db < db.max() - 32
    runs, n = [], 0
    for q in quiet[np.argmax(~quiet): len(quiet) - np.argmax(~quiet[::-1])]:
        n = n + 1 if q else (runs.append(n) or 0)
    pauses = [x * .02 for x in runs if x * .02 >= .15]; spoken = r["seconds"] - sum(pauses)
    r.update(pauses=len(pauses), pause_share=sum(pauses) / r["seconds"], longest=max(pauses, default=0), loudness_spread=float(np.std(db[~quiet])))
    if ref: r["rate"] = len(words(ref)) / max(.5, spoken)
    x = torch.tensor(y[: 15 * 16000])[None].to(DEV)
    with torch.no_grad():
        if MOS is not None: r["utmos"] = float(MOS(x, 16000))
        if ACCENT is not None and lang == "en":
            out = ACCENT(x); out = out[0] if isinstance(out, tuple) else out; p = torch.softmax(out.float(), 1)[0]; r.update(south_asia=float(p[ACCENTS.index("South Asia")]), accent=ACCENTS[int(p.argmax())])
    if lang in ("en", "ur", "hi") and ref:
        seg, _ = EARS.transcribe(y, language=lang, beam_size=5 if CUDA else 1, condition_on_previous_text=False); r["heard"] = " ".join(s.text.strip() for s in seg); r["wer"] = wer(ref, r["heard"])
    return r
S = open(f"{OUT}/scores.jsonl", "w", encoding="utf-8")
def put(**k): S.write(json.dumps(k, ensure_ascii=False) + "\n"); S.flush(); log({a: (round(b, 2) if isinstance(b, float) else b) for a, b in k.items() if a not in ("heard", "text")})

H = "https://huggingface.co/datasets/ASLP-lab/UrduSpeech/resolve/16dd380cfd9049a3db7f06a98e878086916bf833/"
def human(name, lang, want):
    n = 0
    for part in ("short", "long"):
        for cat in ("DRAMA", "INTERVIEWS", "PODCAST", "NEWS", "FILM", "ROADSIDE"):
            base = f"benchmark/US-benchmark-{name}/{part}/{cat}/"
            try: rows = [json.loads(l) for l in urllib.request.urlopen(H + base + "clean_transcription.jsonl", timeout=60).read().decode("utf-8").splitlines() if l.strip()]
            except Exception: continue
            took = 0
            for r in rows:
                try:
                    if n >= want or took >= max(3, want // 8) or not 4 <= float(r["Duration_seconds"]) <= 14: continue
                    f = "/tmp/h.wav"; open(f, "wb").write(urllib.request.urlopen(H + base + "audio/" + urllib.parse.quote(r["Audio_Clip"]), timeout=60).read())
                    put(who="human", part=name, id=cat, **measure(f, lang, r.get("ground_truth") or "")); n += 1; took += 1
                except Exception as e: log("human", repr(e)[:150])
if "human" in ASK: human("EngPk", "en", 40); human("Std", "ur", 16)


for made in inputs("made.jsonl") + inputs("audio*.jsonl"):
    for row in map(json.loads, open(made, encoding="utf-8")):
        path = os.path.join(os.path.dirname(made), row.get("file") or f"{row['part']}/{row['id']}.wav")
        if not os.path.exists(path): continue
        try: put(**{**row, **measure(path, row.get("lang", "en"), row["text"])})
        except Exception: traceback.print_exc()
if not inputs("made.jsonl") + inputs("audio*.jsonl"):   # a design run made before it kept its own list
    for path in inputs("out/*/*.wav"):
        part, name = path.split("/")[-2], path.split("/")[-1][:-4]
        try: put(who="voxcpm2", part=part, id=name, **measure(path, "hi" if name.startswith("hi") and "-" not in name else "en", ""))
        except Exception: traceback.print_exc()
log("done")
