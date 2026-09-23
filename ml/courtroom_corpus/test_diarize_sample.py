import socket
_orig = socket.getaddrinfo
def ipv4_only(*args, **kwargs):
    return [r for r in _orig(*args, **kwargs) if r[0] == socket.AF_INET]
socket.getaddrinfo = ipv4_only

import json
import os
import time

from pyannote.audio import Pipeline

token = os.environ.get("HF_TOKEN")
if not token:
    raise SystemExit("HF_TOKEN not set")

start = time.time()
pipeline = Pipeline.from_pretrained("pyannote/speaker-diarization-3.1", token=token)
print(f"Pipeline loaded in {time.time() - start:.1f}s")

start = time.time()
output = pipeline("raw/sample_clip.m4a")
diarization = output.speaker_diarization
turns = [
    {"start": turn.start, "end": turn.end, "speaker_label": speaker}
    for turn, _, speaker in diarization.itertracks(yield_label=True)
]
print(f"Diarized 3-min clip in {time.time() - start:.1f}s")
print(f"Speaker turns: {len(turns)}")

with open("diarization_sample_test.json", "w", encoding="utf-8") as f:
    json.dump({"turns": turns}, f, indent=2)

for turn in turns[:30]:
    print(f"[{turn['start']:.1f}-{turn['end']:.1f}] {turn['speaker_label']}")
