"""A second listening for lines the pack would leave out (D-434): python listen_again.py --lines lines.json --render DIR [DIR ...]

The render's recogniser sometimes stopped writing before a long line had ended (17 seconds and more), so a whole recording read as
one with its ending lost. This sends each refused recording, in pieces cut at its pauses, to the court's running recogniser and
prints what it heard beside the line. It decides nothing: a person reads the pairs and names the good ones to build_pack.py
--accept, one key a line with the reason after it.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import urllib.request
import wave
from pathlib import Path

import numpy as np

from build_pack import read, refused

RATE = 16000


def pieces(samples: np.ndarray, longest: float = 11.0) -> list[np.ndarray]:
    """The recording cut at its quietest place in each stretch, so that no word is halved."""
    out = []
    while samples.size > longest * RATE:
        window = samples[int(5 * RATE):int(longest * RATE)]
        rows = np.abs(window[: window.size // 1600 * 1600]).reshape(-1, 1600).mean(axis=1)
        cut = int(5 * RATE) + int(rows.argmin()) * 1600 + 800
        out.append(samples[:cut])
        samples = samples[cut:]
    return out + [samples]


def hear(samples: np.ndarray, url: str) -> str:
    body = io.BytesIO()
    with wave.open(body, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes((np.clip(samples, -1, 1) * 32767).astype(np.int16).tobytes())
    request = urllib.request.Request(url, data=body.getvalue(), headers={"Content-Type": "audio/wav"})
    with urllib.request.urlopen(request, timeout=60) as reply:
        return json.load(reply)["text"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lines", type=Path, required=True)
    parser.add_argument("--render", type=Path, nargs="+", required=True)
    parser.add_argument("--url", default=os.getenv("NIZAM_SPEECH_ROUTE") or "http://127.0.0.1:8080/v1/speech")
    args = parser.parse_args()
    wanted = {line["key"]: line for line in json.loads(args.lines.read_text(encoding="utf-8"))}
    for key, (take, audio) in refused(args.render, wanted).items():
        line = wanted[key]
        language = "en" if line["language"] == "en" else "ur"
        heard = " / ".join(hear(piece, f"{args.url}?language={language}") for piece in pieces(read(audio, RATE)))
        print(f"## {key} {line['part']}\n   line   {line['text']}\n   first  {take['heard']}\n   again  {heard}")


if __name__ == "__main__":
    main()
