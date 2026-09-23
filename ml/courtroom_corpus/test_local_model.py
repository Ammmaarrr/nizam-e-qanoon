import socket
_orig = socket.getaddrinfo
def ipv4_only(*args, **kwargs):
    return [r for r in _orig(*args, **kwargs) if r[0] == socket.AF_INET]
socket.getaddrinfo = ipv4_only

import json
import time

from faster_whisper import WhisperModel

MODEL_DIR = "models/faster-whisper-small"

start = time.time()
model = WhisperModel(MODEL_DIR, device="cpu", compute_type="int8")
print(f"Model loaded from local files in {time.time() - start:.1f}s")

start = time.time()
segments, info = model.transcribe("raw/sample_clip.m4a", vad_filter=True)
result = {
    "detected_language": info.language,
    "language_probability": info.language_probability,
    "segments": [{"start": s.start, "end": s.end, "text": s.text.strip()} for s in segments],
}
print(f"Transcribed 3-min clip in {time.time() - start:.1f}s")
print(f"Detected language: {result['detected_language']} (p={result['language_probability']:.2f})")
print(f"Segments: {len(result['segments'])}")

with open("transcripts_sample_test.json", "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

for seg in result["segments"][:25]:
    print(f"[{seg['start']:.1f}-{seg['end']:.1f}] {seg['text']}")
