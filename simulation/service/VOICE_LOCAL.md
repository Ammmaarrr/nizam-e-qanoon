# Speech in the courtroom service

Unity sends recordings and text to the service on port 8100 and holds no key. This page says what runs and how to install it;
`docs/COURT-VOICES.md` says why the voices are as they are.

## What the court says

| Order | Voice | Needs |
|---|---|---|
| 1 | The case's own lines, recorded ahead of time | `simulation/voice_pack/` (made with `tools/voices/build_pack.py`; not in git) |
| 2 | Any other line, in the same character's voice | `setup_local_voice.py --live`, and the pack, which holds each character's voice |
| 3 | Kokoro (English) and Piper (Urdu) | `setup_local_voice.py` |

`POST /voice/tts` takes the part, the text and the language and returns `audio/wav`. A line the case file fixes is kept once
made; a line from a player or a model is made fresh and never stored.

## What the player says

`POST /voice/stt?language=auto|en|ur` takes `audio/wav` and returns the words.

- With a GPU session up (`tools/kaggle/nq_connect.sh` sets `NQ_SPEECH_URL` and `NQ_SPEECH_TOKEN`), whisper-large-v3-turbo, served in 8 bits
  (D-442), reads it. The recording is sent as Ogg Opus, about a sixth of the size.
- Without one, or when it is more than 2.5 seconds late and the laptop's own reading is English, the laptop's `base` model does.
- On 32 court lines the GPU, then in 16 bits, got 2.7% of English words wrong and 9.3% of Urdu; the laptop's own model got 1.6%
  and 26.5%. The GPU's model in 8 bits reads them as well. **Urdu by voice needs the GPU session.** Those lines were spoken by
  synthetic voices: on 30 clips of real recorded Urdu it got 25.1% wrong (docs/MODEL-EVALUATIONS.md §8c).

## Install

In WSL, from the repository root, with the service's environment active:

```bash
python -m pip install -r simulation/service/requirements.txt
python simulation/service/setup_local_voice.py          # Kokoro and Piper
python simulation/service/setup_local_voice.py --live   # the characters' own voices, for lines nobody recorded
```

`GET /voice/ready` says what is present: `recorded_lines`, `live_voice`, `tts_english_cast_present`, `stt_gpu_configured`.

## Settings

| Variable | Meaning |
|---|---|
| `NQ_VOICE_PACK_DIR` | where the recorded lines are |
| `NQ_LIVE_VOICE` | llama.cpp's server for the live voice, by path or by address |
| `NQ_SPEECH_URL`, `NQ_SPEECH_TOKEN` | the GPU recogniser |
| `NQ_VOICE_STT_MODEL` | the laptop's own recogniser (`base`) |
| `NQ_VOICE_WARM` | make the fixed lines ready at start-up (default on) |

ElevenLabs (`NQ_ELEVENLABS_API_KEY`) is still supported for text sent as Urdu, and is off without a key.
