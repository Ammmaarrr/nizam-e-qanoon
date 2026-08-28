# Local voice service

The active FastAPI service owns local STT/TTS. Unity sends only WAV audio/text to `http://127.0.0.1:8100/voice`; it has no provider key.

## Installation

```powershell
cd D:\fyp\simulation
python -m pip install -r service\requirements.txt
python service\setup_local_voice.py
$env:NQ_LLM_MODE = 'scripted' # optional: keep the existing deterministic backend demo
python -m uvicorn service.app.main:app --host 127.0.0.1 --port 8100
```

The first `/voice/stt` request downloads the `base` faster-whisper model to the standard Hugging Face cache and loads it on CPU as INT8. `setup_local_voice.py` downloads Piper's `en_US-lessac-medium`, `en_US-amy-medium`, and `en_US-ryan-medium` voices into `service/voice_models`; Unity maps judge, defence, prosecution, and witness IDs to these model names in `VoiceConfig.json`, with the judge voice as the safe fallback. On this machine, the generated-audio self-check measured 5.780 s for first model load in a process, 1.006 s warm STT, and 0.100 s warm TTS; the transcript changed `Counsel` to `Council`, so student transcripts must remain reviewable. The actual active HTTP sequence measured 0.916 s warm STT, 0.214 s warm TTS, and 0.013 s scripted-backend time (1.143 s sum, excluding recording/playback).

Check availability with `http://127.0.0.1:8100/voice/ready`. `POST /voice/stt` accepts `audio/wav` and returns `{ "text": "..." }`; `POST /voice/tts` accepts the Unity speech request and returns `audio/wav`.

This is English-first. Pakistani English, Urdu, and Roman Urdu must be measured using [../../unity/VOICE_TEST_SET.md](../../unity/VOICE_TEST_SET.md) before making quality claims. The CPU configuration is intentional for this laptop; see the `ponytail:` comment in `app/voice.py` before changing it.
