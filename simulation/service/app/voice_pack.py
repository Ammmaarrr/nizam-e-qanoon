"""The recorded lines of the case (D-434): every line the case file fixes, performed ahead of time and kept whole.

A flat voice comes partly from saying a line a sentence at a time on a small model. The fixed lines are therefore made once,
whole, by a larger model on a GPU (tools/kaggle/voice_render_kernel.py) from the part's own voice and the note of its moment
(delivery.py), checked against their words, and served from here with no wait. A line that is not in the pack, or whose words
have changed since, is simply not found, and is spoken by the voice on this machine as before."""
from __future__ import annotations

import hashlib
import io
import json
import re
from pathlib import Path

import numpy as np

from .speech_chunks import sentences

SENTENCE_GAP, LEAD_GAP = .34, .16   # seconds of quiet between joined recordings: after a sentence, and after "... the following:"
_LEAD = re.compile(r":\s+(?=[A-Z])")


def key_of(part: str, text: str) -> str:
    return hashlib.sha256(f"{part}\n{' '.join(text.split())}".encode("utf-8")).hexdigest()[:20]


def units(text: str) -> list[str]:
    """The smallest pieces a line is recorded in: its sentences, and an opening such as "The defence established the
    following:" apart from the finding it introduces, so a judgment is put together from recordings of its parts."""
    found: list[str] = []
    for sentence in sentences(text):
        cut = _LEAD.search(sentence)
        found += [sentence] if cut is None else [sentence[:cut.start() + 1], sentence[cut.end():]]
    return found


class VoicePack:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        manifest = folder / "manifest.json"
        self.manifest = json.loads(manifest.read_text(encoding="utf-8")) if manifest.is_file() else {}
        self.lines: dict[str, dict] = {key: item for key, item in self.manifest.get("lines", {}).items() if (folder / item["file"]).is_file()}

    def __len__(self) -> int:
        return len(self.lines)

    def find(self, part: str, text: str) -> list[dict] | None:
        """The recordings that say this line: the whole line, or its parts in order, the longest runs first; else None."""
        if key_of(part, text) in self.lines:
            return [self.lines[key_of(part, text)]]
        pieces, found, start = units(text), [], 0
        while start < len(pieces):
            for end in range(len(pieces), start, -1):
                item = self.lines.get(key_of(part, " ".join(pieces[start:end])))
                if item is not None:
                    found.append(item)
                    start = end
                    break
            else:
                return None
        return found or None

    def has(self, part: str, text: str) -> bool:
        return self.find(part, text) is not None

    def samples(self, part: str, text: str) -> tuple[np.ndarray, int] | None:
        """The line's recording as mono float samples and its rate, or None when the pack cannot say all of it."""
        found = self.find(part, text)
        if found is None:
            return None
        spoken: list[np.ndarray] = []
        rate = 0
        for item in found:
            piece, rate = decode((self.folder / item["file"]).read_bytes())
            spoken += [piece, np.zeros(int(rate * (LEAD_GAP if item["text"].endswith(":") else SENTENCE_GAP)), np.float32)]
        return np.concatenate(spoken[:-1]), rate


def decode(audio: bytes) -> tuple[np.ndarray, int]:
    """Compressed speech (Ogg Opus) as mono float samples. PyAV comes with the speech recogniser."""
    import av

    pieces: list[np.ndarray] = []
    with av.open(io.BytesIO(audio)) as container:
        stream = container.streams.audio[0]
        rate = stream.rate
        resampler = av.AudioResampler(format="flt", layout="mono", rate=rate)
        for frame in container.decode(stream):
            pieces += [out.to_ndarray().ravel() for out in resampler.resample(frame)]
        pieces += [out.to_ndarray().ravel() for out in resampler.resample(None)]
    return np.concatenate(pieces).astype(np.float32) if pieces else np.zeros(0, np.float32), rate
