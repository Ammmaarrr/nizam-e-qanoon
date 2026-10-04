"""Urdu text-to-speech test: ElevenLabs (eleven_multilingual_v2) vs. the earlier MMS-TTS test.

The user's feedback on MMS-TTS: understandable but sounds like a non-native (Pashto-accented) Urdu speaker.
This tries ElevenLabs' multilingual model on the same eight courtroom lines, so the two are directly comparable.

The API key lives only in the user's own HACKAT project .env (outside this repo) and is read from there at
run time; it is never printed, logged, or written into any file this script creates. Uses the user's existing
ElevenLabs creator-plan account — keep usage modest (these 8 short lines are a few thousand characters).

Usage:
    "/c/Users/PC/AppData/Local/Programs/Python/Python312/python.exe" elevenlabs_urdu_test.py
Writes samples_elevenlabs/<n>.mp3 (+ .wav for the Whisper check) and samples_elevenlabs/results.json.
"""
import json
import subprocess
import time
from pathlib import Path

import requests

ENV_FILE = Path(r"C:\Users\PC\OneDrive - Higher Education Commission\Desktop\HACKAT\ai-apprentice\.env")
OUT = Path(__file__).parent / "samples_elevenlabs"
MODEL_ID = "eleven_multilingual_v2"
# Same lines as mms_urdu_test.py, so the two tests are directly comparable.
LINES = [
    ("court_rise", "عدالت! سب کھڑے ہو جائیں۔"),
    ("opening", "تشریف رکھیے۔ فوجداری اپیل نمبر دو سو سینتالیس، سال دو ہزار چھبیس، احمد خان بنام سرکار۔"),
    ("invite_counsel", "وکیلِ صفائی، آپ اپنے دلائل شروع کر سکتے ہیں۔"),
    ("argument", "استغاثہ یہ ثابت کرنے میں ناکام رہا ہے کہ ملزم وقوعہ کے وقت موقع پر موجود تھا۔"),
    ("witness", "گواہ نے پولیس کو دیے گئے ابتدائی بیان میں ملزم کا چہرہ نہیں پہچانا تھا۔"),
    ("legal_reference", "مائی لارڈ، دفعہ تین سو دو تعزیراتِ پاکستان کے تحت دی گئی سزا برقرار نہیں رہ سکتی۔"),
    ("numerals", "اپیل نمبر دو سو سینتالیس بیسلہ دو ہزار چھبیس کی سماعت ملتوی کی جاتی ہے۔"),  # numerals spelled out (MMS test: digits failed)
    ("judgment", "اپیل منظور کی جاتی ہے۔ سزا کالعدم قرار دی جاتی ہے اور اپیل کنندہ کو بری کیا جاتا ہے۔"),
]


def load_api_key() -> str:
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("ELEVENLABS_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("ELEVENLABS_API_KEY not found in the HACKAT .env file")


def pick_voice(session: requests.Session) -> tuple[str, str]:
    """A premade voice ElevenLabs documents as supporting the multilingual model."""
    response = session.get("https://api.elevenlabs.io/v1/voices", timeout=30)
    response.raise_for_status()
    voices = response.json()["voices"]
    premade = [v for v in voices if v.get("category") == "premade"] or voices
    chosen = next((v for v in premade if v["name"].lower() == "rachel"), premade[0])
    return chosen["voice_id"], chosen["name"]


def main() -> None:
    OUT.mkdir(exist_ok=True)
    key = load_api_key()
    session = requests.Session()
    session.headers.update({"xi-api-key": key})
    models = session.get("https://api.elevenlabs.io/v1/models", timeout=30).json()
    available = {m["model_id"] for m in models}
    model_id = MODEL_ID if MODEL_ID in available else next((m["model_id"] for m in models if "multilingual" in m["model_id"]), "eleven_multilingual_v2")
    voice_id, voice_name = pick_voice(session)
    print(f"model: {model_id} | voice: {voice_name} ({voice_id})", flush=True)

    results = {"model_id": model_id, "voice_id": voice_id, "voice_name": voice_name, "lines": []}
    total_characters = 0
    for name, text in LINES:
        began = time.time()
        response = session.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
            json={"text": text, "model_id": model_id, "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}},
            timeout=120,
        )
        if response.status_code != 200:
            print(f"{name:<16} FAILED {response.status_code}: {response.text[:200]}", flush=True)
            results["lines"].append({"name": name, "text": text, "error": f"{response.status_code}: {response.text[:300]}"})
            continue
        mp3_path = OUT / f"{name}.mp3"
        mp3_path.write_bytes(response.content)
        wav_path = OUT / f"{name}.wav"
        subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(mp3_path), "-ar", "16000", "-ac", "1", str(wav_path)], check=True)
        seconds = time.time() - began
        total_characters += len(text)
        results["lines"].append({"name": name, "text": text, "synthesis_seconds": round(seconds, 2), "bytes": len(response.content)})
        print(f"{name:<16} synthesised in {seconds:4.1f}s ({len(response.content)} bytes)", flush=True)
    results["total_characters"] = total_characters
    (OUT / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"total characters sent: {total_characters}")


if __name__ == "__main__":
    main()
