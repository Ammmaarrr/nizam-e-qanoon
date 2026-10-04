"""Urdu text-to-speech test for the courtroom: Meta MMS-TTS (facebook/mms-tts-urd-script_arabic, VITS) on CPU.

Piper (the courtroom's current TTS) has no Urdu voice, so Urdu is shown as text only. This checks whether MMS can
speak courtroom Urdu on this laptop: speed (real-time factor), characters the model cannot read (dropped silently
by the tokenizer), and audio for a native speaker to judge. Licence: CC-BY-NC 4.0 (non-commercial; fine for the FYP).

Usage (from the corpus venv, which has torch + transformers):
    set HF_HOME=D:\\hf_cache
    D:\\fyp\\ml\\courtroom_corpus\\.venv\\Scripts\\python.exe mms_urdu_test.py
Writes samples/<n>.wav and samples/results.json.
"""
import json
import time
from pathlib import Path

import numpy as np
import torch
from scipy.io import wavfile
from transformers import AutoTokenizer, VitsModel

MODEL = "facebook/mms-tts-urd-script_arabic"
OUT = Path(__file__).parent / "samples"
LINES = [  # courtroom lines; wording to be checked by a native speaker
    ("court_rise", "عدالت! سب کھڑے ہو جائیں۔"),
    ("opening", "تشریف رکھیے۔ فوجداری اپیل نمبر دو سو سینتالیس، سال دو ہزار چھبیس، احمد خان بنام سرکار۔"),
    ("invite_counsel", "وکیلِ صفائی، آپ اپنے دلائل شروع کر سکتے ہیں۔"),
    ("argument", "استغاثہ یہ ثابت کرنے میں ناکام رہا ہے کہ ملزم وقوعہ کے وقت موقع پر موجود تھا۔"),
    ("witness", "گواہ نے پولیس کو دیے گئے ابتدائی بیان میں ملزم کا چہرہ نہیں پہچانا تھا۔"),
    ("legal_reference", "مائی لارڈ، دفعہ تین سو دو تعزیراتِ پاکستان کے تحت دی گئی سزا برقرار نہیں رہ سکتی۔"),
    ("numerals", "اپیل نمبر 247/2026 کی سماعت ملتوی کی جاتی ہے۔"),
    ("judgment", "اپیل منظور کی جاتی ہے۔ سزا کالعدم قرار دی جاتی ہے اور اپیل کنندہ کو بری کیا جاتا ہے۔"),
]


def main() -> None:
    OUT.mkdir(exist_ok=True)
    started = time.time()
    tokenizer = AutoTokenizer.from_pretrained(MODEL)
    model = VitsModel.from_pretrained(MODEL).eval()
    load_seconds = time.time() - started
    vocab = set(tokenizer.get_vocab())
    results = {"model": MODEL, "load_seconds": round(load_seconds, 1), "uroman_required": bool(getattr(tokenizer, "is_uroman", False)),
               "sampling_rate": model.config.sampling_rate, "lines": []}
    for name, text in LINES:
        unknown = sorted({ch for ch in text if ch not in vocab and not ch.isspace()})
        inputs = tokenizer(text, return_tensors="pt")
        torch.manual_seed(7)  # VITS sampling is stochastic; fixed for repeatable listening
        began = time.time()
        with torch.no_grad():
            audio = model(**inputs).waveform[0].numpy()
        seconds = time.time() - began
        duration = len(audio) / model.config.sampling_rate
        wavfile.write(OUT / f"{name}.wav", model.config.sampling_rate, (np.clip(audio, -1, 1) * 32767).astype(np.int16))
        results["lines"].append({"name": name, "text": text, "audio_seconds": round(duration, 2), "synthesis_seconds": round(seconds, 2),
                                 "real_time_factor": round(seconds / duration, 2) if duration else None, "characters_not_in_model": unknown})
        print(f"{name:<16} {duration:5.1f}s audio in {seconds:4.1f}s  unknown chars: {''.join(unknown) or '-'}", flush=True)
    (OUT / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"model load {load_seconds:.0f}s; uroman required: {results['uroman_required']}")


if __name__ == "__main__":
    main()
