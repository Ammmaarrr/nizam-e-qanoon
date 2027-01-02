"""The case's fixed lines, performed (D-434). Runs on a Kaggle GPU (both T4s) or, slowly, on its CPU.

Reads a private dataset: lines.json (part, text, say, note, and a key for each line) and refs/<part>.wav (the voice chosen for
that part, itself designed from a description, never a real person). VoxCPM2 says each line whole, in the part's voice and with
its note. Every take is checked: the words (Whisper large-v3), the same voice as the reference (ECAPA), naturalness (UTMOS22).
A take that says the wrong words or is not the part's voice is made again, up to __HOURS__ (hours, then the most takes a line).
A line in the court's Urdu is given in Devanagari and checked by its letters, since Urdu and Hindi spell one sound several ways.
Output: out/<key>.flac, out/audio-<worker>.jsonl and out/takes-<worker>.jsonl, one row per take with every figure; the chosen take is the one kept.
"""
import glob, json, os, re, subprocess, sys, time, traceback, unicodedata
OUT = "/kaggle/working/out"; os.makedirs(OUT, exist_ok=True); T0 = time.time(); ASK = "__HOURS__".split(); HOURS, TAKES = float(ASK[0]), int(ASK[1]) if len(ASK) > 1 else 4
ME = int(os.environ.get("WORKER", "-1"))
def log(*a): print(f"{time.time() - T0:7.0f} [{ME}]", *a, flush=True)
if ME < 0:   # the parent: install once, then one worker for each GPU
    for pk in (["voxcpm", "faster-whisper", "librosa", "soundfile", "huggingface_hub", "speechbrain", "nvidia-cublas-cu12", "nvidia-cudnn-cu12==9.*"],):
        r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", *pk], capture_output=True, text=True); log("pip", r.returncode, r.stderr[-800:] if r.returncode else "")
    import site, torch   # the word-checker is built for CUDA 12, which the image may no longer hold: its libraries are named to the workers
    LIBS = ":".join([p for s in site.getsitepackages() + [site.getusersitepackages()] for p in glob.glob(f"{s}/nvidia/*/lib")] + [os.environ.get("LD_LIBRARY_PATH", "")])
    n = max(1, torch.cuda.device_count()); log("torch", torch.__version__, "gpus", torch.cuda.device_count(), os.cpu_count(), "cores")
    from huggingface_hub import snapshot_download
    for t in glob.glob("/kaggle/input/**/*.tar", recursive=True): os.makedirs("/tmp/in", exist_ok=True); subprocess.run(["tar", "xf", t, "-C", "/tmp/in"])
    snapshot_download("openbmb/VoxCPM2"); snapshot_download("Systran/faster-whisper-large-v3" if torch.cuda.is_available() else "Systran/faster-whisper-small"); log("models here")
    jobs = [subprocess.Popen([sys.executable, globals().get("__file__") or "/kaggle/src/script.py"], env={**os.environ, "WORKER": str(i), "WORKERS": str(n), "CUDA_VISIBLE_DEVICES": str(i), "LD_LIBRARY_PATH": LIBS}) for i in range(n)]
    for j in jobs: j.wait()
    log("done", len(glob.glob(f"{OUT}/*.flac")), "lines"); sys.exit(0)

import numpy as np, soundfile as sf, librosa, torch
CUDA = torch.cuda.is_available(); DEV = "cuda" if CUDA else "cpu"; N = int(os.environ["WORKERS"])
SRC = os.path.dirname((glob.glob("/kaggle/input/**/lines.json", recursive=True) + glob.glob("/tmp/in/**/lines.json", recursive=True))[0]); LINES = json.load(open(f"{SRC}/lines.json", encoding="utf-8"))
def ref(part): return next(p for p in (f"{SRC}/refs/{part}.wav", f"{SRC}/{part}.wav") if os.path.exists(p))
# longest first within each worker's share, so both finish together
MINE = sorted(LINES, key=lambda l: -len(l["say"]))[ME::N]
from faster_whisper import WhisperModel
EARS = WhisperModel("large-v3" if CUDA else "small", device=DEV, compute_type="int8_float16" if CUDA else "int8")
list(EARS.transcribe(np.zeros(16000, dtype=np.float32), language="en")[0]); log("the word-checker works")   # stops here, before any rendering, if it cannot
MOS = SPK = None
for wait in range(3):
    try: MOS = torch.hub.load("tarepan/SpeechMOS:v1.2.0", "utmos22_strong", trust_repo=True).to(DEV); break
    except Exception as e: log("utmos", repr(e)[:200]); time.sleep(10 + 5 * ME)
try:
    from speechbrain.inference.speaker import EncoderClassifier
    SPK = EncoderClassifier.from_hparams("speechbrain/spkrec-ecapa-voxceleb", savedir=f"/tmp/ecapa{ME}", run_opts={"device": DEV})
except Exception: traceback.print_exc()
def voiceprint(y):
    if SPK is None: return None
    with torch.no_grad(): v = SPK.encode_batch(torch.tensor(y)[None].to(DEV))[0, 0]
    return (v / v.norm()).cpu().numpy()
PRINTS = {p: voiceprint(librosa.load(ref(p), sr=16000)[0]) for p in {l["part"] for l in LINES}}
def words(t): return re.findall(r"[\u0900-\u0963\u0966-\u097F]+|[^\W_]+(?:'[^\W_]+)?", t.lower().replace("’", "'").replace("-", " "))
SAME = str.maketrans({"ँ": "ं", "ऑ": "आ", "ॉ": "ा", "ॅ": "े", "ी": "ि", "ई": "इ", "ू": "ु", "ऊ": "उ", "ै": "े", "ऐ": "ए", "ौ": "ो", "औ": "ओ", "़": "", "्": "", "ण": "न", "ष": "श", "ः": "", "ट": "त", "ड": "द", "ठ": "थ", "ढ": "ध"})
def letters(t, english):
    """The line's sounds as plain letters: vowel lengths, dots and word breaks set aside, an English word written as it is said."""
    t = " ".join(english.get(w, w) for w in words(t)); t = unicodedata.normalize("NFD", t).translate(SAME)
    return re.sub(r"ं(?=.)|न(?=[तदथधकगसचजपब])|म(?=[पब])", "", re.sub(r"[^\u0900-\u097Fa-z0-9]", "", t))
def cer(a, b, english):
    a, b = letters(a, english), letters(b, english); d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, d[0] = d[0], i
        for j, y in enumerate(b, 1): prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (x != y))
    return d[-1] / max(1, len(a))
def wer(a, b):
    a, b = words(a), words(b); d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, d[0] = d[0], i
        for j, y in enumerate(b, 1): prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (x != y))
    return d[-1] / max(1, len(a))
def measure(y48, rate, l):
    y = librosa.resample(y48, orig_sr=rate, target_sr=16000); r = dict(seconds=round(len(y) / 16000, 2)); lang = l.get("lang", "en")
    seg, _ = EARS.transcribe(y, language=lang, beam_size=5, condition_on_previous_text=False); r["heard"] = " ".join(s.text.strip() for s in seg)
    r["wer"] = round(cer(l.get("read", l["say"]), r["heard"], l.get("english", {})) if lang == "hi" else min(wer(l["say"], r["heard"]), wer(l["text"], r["heard"])), 3)
    with torch.no_grad():
        if MOS is not None: r["utmos"] = round(float(MOS(torch.tensor(y[: 16 * 16000])[None].to(DEV), 16000)), 2)
    v = voiceprint(y); r["same"] = round(float(v @ PRINTS[l["part"]]), 3) if v is not None else None
    f0, ok, _ = librosa.pyin(y, fmin=60, fmax=420, sr=16000, frame_length=1024); f = f0[ok & np.isfinite(f0)]
    if len(f) > 10: st = 12 * np.log2(f / np.median(f)); r.update(pitch=round(float(np.median(f))), spread=round(float(np.std(st)), 2))
    r["rate"] = round(len(words(l["say"])) / max(.3, r["seconds"]), 2)
    return r
def trim(y, rate):
    _, (a, b) = librosa.effects.trim(y, top_db=38, frame_length=2048, hop_length=256); return y[max(0, a - int(.06 * rate)): min(len(y), b + int(.12 * rate))]
def good(r, l):
    n = len(words(l["say"])); return r["wer"] <= ((.34 if n < 5 else .2 if n < 12 else .15) if l.get("lang") == "hi" else .34 if n < 5 else .12 if n < 12 else .08) and (r["same"] is None or r["same"] >= .45) and 1.1 <= r["rate"] <= (5.6 if l.get("lang") == "hi" else 5)
def worth(r): return -4 * r["wer"] + .35 * (r.get("utmos") or 3) + 1.2 * (r["same"] or .5) + .06 * min(4.5, r.get("spread", 2))

from voxcpm import VoxCPM
model = VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False, optimize=False, device=DEV); RATE = model.tts_model.sample_rate; log("VoxCPM2", RATE, "lines", len(MINE))
S = open(f"{OUT}/takes-{ME}.jsonl", "w", encoding="utf-8"); best = {}
def left(): return HOURS * 3600 - (time.time() - T0)
def take(l, k):
    seed = 11 + 101 * k; torch.manual_seed(seed); np.random.seed(seed); t = time.time()
    y = np.asarray(model.generate(text=(f"({l['note']})" if l.get("note") else "") + l["say"], reference_wav_path=ref(l["part"]), cfg_value=l.get("cfg", 2.0), inference_timesteps=10 if CUDA else 8), dtype=np.float32)
    made = time.time() - t; y = trim(y, RATE); r = dict(key=l["key"], part=l["part"], moment=l.get("moment"), take=k, render=round(made, 1), **measure(y, RATE, l)); r["ok"] = bool(good(r, l)); r["worth"] = round(worth(r), 3)
    S.write(json.dumps(r, ensure_ascii=False) + "\n"); S.flush()
    old = best.get(l["key"])
    if old is None or (r["ok"], r["worth"]) > (old["ok"], old["worth"]): best[l["key"]] = r; sf.write(f"{OUT}/{l['key']}.flac", y, RATE)
for k in range(TAKES):   # everyone's first take before anyone's second; then only the lines not yet right; last, a rival for the good ones
    todo = MINE if k == 0 else [l for l in MINE if not best.get(l["key"], {}).get("ok")] if k < TAKES - 1 else MINE
    log("round", k, "lines", len(todo), "ok so far", sum(b["ok"] for b in best.values()))
    for i, l in enumerate(todo):
        if left() < 240: log("time is up"); break
        try: take(l, k)
        except Exception: traceback.print_exc()
        if i % 20 == 0: log(k, i, best.get(l["key"]))
with open(f"{OUT}/audio-{ME}.jsonl", "w", encoding="utf-8") as listed:   # what voice_score_kernel.py reads
    for l in MINE:
        if l["key"] in best: listed.write(json.dumps(dict(who="render", part=l["part"], id=l["key"], text=l["text"], say=l["say"], moment=l.get("moment"), file=f"{l['key']}.flac", lang=l.get("lang", "en"))) + "\n")
log("finished", len(best), "ok", sum(b["ok"] for b in best.values()))
