"""The court's voices for a line nobody could record beforehand (D-434): one a player's question or a model's answer brings.

Indic-Mio (SPRINGLab, Apache-2.0; 0.6B, all the languages of the region and English) runs on this machine's processor: a small
language model writes the sound as codes (llama.cpp), and its codec turns them into speech in a given voice (ONNX). The voice is
the 128 numbers the codec's own encoder read from the same reference the recorded lines were made with, kept in the voice pack,
so a character sounds like one person whether a line was recorded or is made now, in English and in Urdu.

When a GPU session serves the same model (D-454, speech_server.py --voice) the codes are written there and only the codec runs here;
if it does not answer, the line is made on this machine as before.

Measured on the project's laptop: about twice as fast as speech, a first sentence ready in about a second and a half. When the
model is not installed, or a line comes out wrong twice, the caller uses the voices it had before (voice_cast.py).
"""
from __future__ import annotations

import atexit
import re
import socket
import subprocess
import threading
import time
from pathlib import Path

import httpx
import numpy as np

RATE, FRAMES, SAMPLES_A_CODE = 44100, 25, 1764   # the codec's rate, its codes a second, and the samples each becomes
FIRST_CODE, CODES = 151669, 12800                # where the sound's own tokens begin in the model's vocabulary
MODEL, DECODER = "indic-mio-q4_k_m.gguf", "mio-decoder.onnx"
AWAY_SECONDS = 60   # how long a GPU that did not answer is left alone


class LiveVoice:
    def __init__(self, folder: Path, server: str, voices: dict[str, list[float]], threads: int = 4, far: str = "", token: str = "") -> None:
        self.folder, self.server, self.threads = folder, server, threads
        self.voices = {part: np.asarray(vector, np.float32)[None] for part, vector in voices.items() if len(vector) == 128}
        self._lock, self._start, self._count = threading.Lock(), threading.Lock(), threading.Lock()   # one line at a time has the processor
        self._asked = 0   # lines somebody is waiting to hear
        self._process: subprocess.Popen | None = None
        self._closed = False
        self._decoder = None
        self._url = server if server.startswith("http") else ""
        self._far, self._token, self._away_until = far.rstrip("/"), token, 0.0   # the GPU session's address, and when to try it again

    def ready(self, part: str) -> bool:
        installed = (self.folder / DECODER).is_file() and (bool(self._far) or bool(self._url) or ((self.folder / MODEL).is_file() and Path(self.server).is_file() if self.server else False))
        return installed and part in self.voices

    @property
    def on_gpu(self) -> bool:
        return bool(self._far) and time.monotonic() >= self._away_until

    def warm(self, here: bool = False) -> None:
        """Loads the codec, and this machine's own model unless a GPU is writing the codes: it takes a gigabyte of memory."""
        with self._start:
            if self._decoder is None:
                import onnxruntime

                options = onnxruntime.SessionOptions()
                options.intra_op_num_threads = self.threads
                self._decoder = onnxruntime.InferenceSession(str(self.folder / DECODER), options, providers=["CPUExecutionProvider"])
            if self._closed:
                raise RuntimeError("the live voice is closed")   # the warm-up may outlive the service by a moment
            if self.on_gpu and not here or self._url and (self._process is None or self._process.poll() is None):
                return
            if not Path(self.server).is_file():
                raise RuntimeError("the live voice is not installed here")
            with socket.socket() as free:
                free.bind(("127.0.0.1", 0))
                port = free.getsockname()[1]
            process = self._process = subprocess.Popen([self.server, "-m", str(self.folder / MODEL), "-t", str(self.threads), "-c", "2048", "-np", "1", "--host", "127.0.0.1", "--port", str(port)],
                                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            atexit.register(self.close)
            url = f"http://127.0.0.1:{port}"
            for _ in range(120):
                if process.poll() is not None:
                    raise RuntimeError("the live voice did not start")
                try:
                    if httpx.get(f"{url}/health", timeout=1).status_code == 200:
                        self._url = url
                        return
                except httpx.HTTPError:
                    pass
                time.sleep(.25)
            self._stop()
            raise RuntimeError("the live voice did not start in time")

    def close(self) -> None:
        """Called as the service stops, not only at exit: a server stopped by a signal never reaches Python's exit hooks,
        and the model would be left running with a gigabyte of memory."""
        self._closed = True
        self._stop()

    def _stop(self) -> None:
        process, self._process = self._process, None
        if process is not None and process.poll() is None:
            process.terminate()

    def say(self, part: str, text: str, seed: int = 7, ahead: bool = False) -> tuple[np.ndarray, int]:
        """The line in the part's voice. A reading of an unlikely length (a loop, or words dropped) is made once more, then refused.
        A line made `ahead` of need gives way to every line somebody is waiting to hear."""
        self.warm()
        if not ahead:
            with self._count:
                self._asked += 1
            try:
                return self._say(part, text, seed)
            finally:
                with self._count:
                    self._asked -= 1
        while self._asked:
            time.sleep(.05)
        return self._say(part, text, seed)

    def _say(self, part: str, text: str, seed: int) -> tuple[np.ndarray, int]:
        if self.on_gpu:   # several lines at once, each waiting for nobody: only the codec is shared
            try:
                for attempt in range(2):
                    codes = self._codes(text, seed + attempt, far=True)
                    if plausible(text, len(codes)):
                        with self._lock:
                            return self._sound(codes, self.voices[part]), RATE
            except (httpx.HTTPError, KeyError, ValueError):
                self._away_until = time.monotonic() + AWAY_SECONDS
            self.warm(here=True)
        with self._lock:
            for attempt in range(2):
                codes = self._codes(text, seed + attempt)
                if plausible(text, len(codes)):
                    return self._sound(codes, self.voices[part]), RATE
        raise ValueError("the live voice did not say the line")

    def _codes(self, text: str, seed: int, far: bool = False) -> list[int]:
        longest = int(60 + 1.4 * FRAMES * expected_seconds(text))
        # top_k first: without it every one of 164,000 tokens is sorted for each code, which alone is slower than speech
        body = {"prompt": f"<|im_start|>user\n{text}<|im_end|>\n<|im_start|>assistant\n", "n_predict": min(longest, 1800), "temperature": .8, "top_p": .9, "top_k": 80, "min_p": 0,
                "samplers": ["top_k", "top_p", "temperature"], "seed": seed, "return_tokens": True, "cache_prompt": False}
        address, headers, patience = (self._far, {"Authorization": f"Bearer {self._token}"}, 20) if far else (self._url, {}, 120)
        tokens = httpx.post(f"{address}/completion", json=body, headers=headers, timeout=patience).raise_for_status().json()["tokens"]
        return [token - FIRST_CODE for token in tokens if FIRST_CODE <= token < FIRST_CODE + CODES]

    def _sound(self, codes: list[int], voice: np.ndarray) -> np.ndarray:
        feed = {"codes": np.asarray([codes], np.int64), "speaker": voice, "length": np.asarray([len(codes) * SAMPLES_A_CODE], np.float32)}
        samples = self._decoder.run(None, feed)[0].ravel().astype(np.float32)
        peak = float(np.max(np.abs(samples))) if samples.size else 0.0
        return samples if peak <= .97 else samples * (.97 / peak)


def expected_seconds(text: str) -> float:
    """About how long the words take to say: four syllables a second, counted by vowels in English and by letters elsewhere."""
    latin = len(re.findall(r"[aeiouy]+", text.lower()))
    other = len(re.findall(r"[؀-ۿऀ-ॿ]", text)) / 2.2
    return max(.6, (latin + other) / 4.2)


def plausible(text: str, codes: int) -> bool:
    return .45 * expected_seconds(text) <= codes / FRAMES <= 2.4 * expected_seconds(text) + 1.0
