# Kaggle GPU kernel (D-213): Urdu (Arabic script or Roman Urdu) legal questions into English, by each candidate
# translation model, with the prompt its model card documents. The dataset holds questions.json [{id, text, script}]
# (dev golden Urdu cases; tools/kaggle/translate_export.py) and models.json [slug, ...]. Output: out/translations.json
# {slug: {id: text}}, out/run.json (revisions, versions, seconds, errors). Greedy decoding, 256 new tokens.
import glob
import json
import os
import subprocess
import sys
import time
import traceback

OUT = "/kaggle/working/out"
os.makedirs(OUT, exist_ok=True)
if len(sys.argv) == 1:                                     # the parent installs once; each model runs in a child
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "transformers", "accelerate", "sentencepiece"],
                   check=False)
import torch  # noqa: E402
import transformers  # noqa: E402
from huggingface_hub import HfApi  # noqa: E402
from transformers import (AutoModelForCausalLM, AutoModelForSeq2SeqLM, AutoTokenizer)  # noqa: E402

HY = ("Translate the following text into English. Note that you should only output the translated result without any "
      "additional explanation:\n\n{t}")                      # Hy-MT3's documented English prompt
MODELS = {
    "hy-mt3-7b": ("tencent/Hy-MT3-7B", "chat", HY),
    "madlad400-7b": ("google/madlad400-7b-mt", "seq2seq", "<2en> {t}"),
    "gemmax2-9b": ("ModelSpace/GemmaX2-28-9B-v0.1", "plain", "Translate this from Urdu to English:\nUrdu: {t}\nEnglish:"),
    "gemma-4-e4b": ("google/gemma-4-E4B-it", "chat",
                    "Translate this Urdu question (it may be written in Urdu script or in Roman Urdu) into English. "
                    "Output only the translation.\n\n{t}"),
}
qs = json.load(open(sorted(glob.glob("/kaggle/input/**/questions.json", recursive=True))[0], encoding="utf-8"))
wanted = json.load(open(sorted(glob.glob("/kaggle/input/**/models.json", recursive=True))[0]))
run = {"questions": len(qs), "transformers": transformers.__version__, "torch": torch.__version__, "models": {}}
out = {}


def save():
    json.dump(run, open(f"{OUT}/run.json", "w"), indent=1)
    json.dump(out, open(f"{OUT}/translations.json", "w"), ensure_ascii=False, indent=1)


def one(slug):
    """one model, in its own process (D-214): a model that fails can never leave the GPUs full for the next"""
    hub, kind, tmpl = MODELS[slug]
    rec = {"hub": hub}
    t0 = time.time()
    res = {}
    try:
        rec["revision"] = HfApi().model_info(hub).sha
        tok = AutoTokenizer.from_pretrained(hub, trust_remote_code=True)
        cls = AutoModelForSeq2SeqLM if kind == "seq2seq" else AutoModelForCausalLM
        m = cls.from_pretrained(hub, torch_dtype=torch.float16 if kind == "seq2seq" else torch.bfloat16
                                if torch.cuda.is_bf16_supported() else torch.float16, device_map="auto",
                                trust_remote_code=True).eval()
        for q in qs:
            text = tmpl.format(t=q["text"])
            if kind == "chat":
                # transformers 5 returns a BatchEncoding here, not a tensor (the first run's Hy-MT3 failure)
                enc = tok.apply_chat_template([{"role": "user", "content": text}], add_generation_prompt=True,
                                              return_tensors="pt", return_dict=True)
                ids = enc["input_ids"]
            else:
                ids = tok(text, return_tensors="pt").input_ids
            ids = ids.to(m.device)
            with torch.inference_mode():
                g = m.generate(input_ids=ids, max_new_tokens=256, do_sample=False)
            new = g[0] if kind == "seq2seq" else g[0, ids.shape[1]:]
            res[q["id"]] = tok.decode(new, skip_special_tokens=True).strip().split("\n")[0].strip()
            print(slug, q["id"], "->", res[q["id"]][:100], flush=True)
        rec.update(ok=True, seconds=round(time.time() - t0))
    except Exception as e:  # noqa: BLE001
        rec.update(ok=False, seconds=round(time.time() - t0), error=repr(e)[:500], trace=traceback.format_exc()[-2500:])
        print(slug, "FAILED", repr(e)[:300], flush=True)
    json.dump(dict(rec=rec, res=res), open(f"{OUT}/one-{slug}.json", "w"), ensure_ascii=False)


if len(sys.argv) > 1:
    one(sys.argv[1])
else:
    for slug in wanted:
        subprocess.run([sys.executable, os.path.abspath(__file__), slug], check=False)
        try:
            d = json.load(open(f"{OUT}/one-{slug}.json", encoding="utf-8"))
            run["models"][slug] = d["rec"]
            if d["rec"].get("ok"):
                out[slug] = d["res"]
        except FileNotFoundError:
            run["models"][slug] = {"ok": False, "error": "the model's process wrote nothing (crashed)"}
        save()
    print("done", flush=True)
