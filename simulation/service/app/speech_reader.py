"""Speech to text for a hearing in English, Urdu and Roman-Urdu speech (D-431).

Counsel does not say which language comes next, so the language is heard, not configured: the recogniser scores the opening
of the recording, and what it calls Hindi, Punjabi or Sindhi is taken as Urdu, since spoken Urdu is what it is hearing in a
Lahore courtroom. The recogniser is also told the words this court uses.

Where it runs: a GPU server when one is connected (NQ_SPEECH_URL, tools/kaggle/speech_server.py), otherwise this machine.
A GPU that does not answer is left alone for a minute, so a dead tunnel costs one short wait and not one per sentence.
The recording goes to it compressed, a sixth of the size, since the way there is a home connection. When it is late all
the same, this machine reads the recording too, and its reading is taken if it is English: there the two are equally
accurate, and in Urdu they are not, so Urdu waits for the GPU. A recording is never stored, here or there.
"""
from __future__ import annotations

import io
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as Late
from dataclasses import dataclass

import httpx

from .config import Settings
from .gloss import gloss
from .speech_server import read_words

REST_SECONDS = 60
LATE_SECONDS = 2.5   # the GPU answers in about one second; past this, this machine starts reading as well
_FAILED = (httpx.HTTPError, ValueError, KeyError)


def packed(samples, rate: int = 16000) -> bytes:
    """The recording as Ogg Opus at 64 kbit/s, about a sixth of the bytes. Read the same as the WAV on the 32 court lines but for
    one letter; at 32 kbit/s two more Urdu words went wrong (D-431)."""
    import av
    import numpy as np
    out, pcm = io.BytesIO(), (np.clip(samples, -1, 1) * 32767).astype(np.int16)[None]
    with av.open(out, "w", format="ogg") as container:
        stream = container.add_stream("libopus", rate=rate, layout="mono", options={"b": "64000", "application": "voip"})
        for start in range(0, pcm.shape[1], 320):
            block = pcm[:, start:start + 320]
            frame = av.AudioFrame.from_ndarray(np.pad(block, ((0, 0), (0, 320 - block.shape[1]))), format="s16", layout="mono")
            frame.rate, frame.pts = rate, start
            container.mux(stream.encode(frame))
        container.mux(stream.encode(None))
    return out.getvalue()


@dataclass(frozen=True)
class SpeechResult:
    text: str
    language: str        # en | ur
    engine: str          # gpu | local
    seconds: float


# What a recogniser writes when it is given silence or noise: known, fixed phrases, never something counsel said alone.
_NOTHING = re.compile(r"^\W*(?:you|thank you(?: very much| for watching)?|thanks for watching|please subscribe|bye|\[?music\]?|subtitles? by .*|شکریہ|سبسکرائب.*)\W*$", re.I)


def sounds_empty(text: str) -> bool:
    return not re.search(r"\w", text) or bool(_NOTHING.match(text))


class SpeechReader:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._model = None
        self._load, self._use = threading.Lock(), threading.Lock()
        self._gpu_rests_until = 0.0
        self._gpu_opens_packed = True   # an older server reads WAV only and says so once
        self._sending = ThreadPoolExecutor(2, thread_name_prefix="speech")

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def model(self):
        with self._load:
            if self._model is None:
                from faster_whisper import WhisperModel
                self._model = WhisperModel(self.settings.voice_stt_model, device="cpu", compute_type="int8", cpu_threads=4)
            return self._model

    def read(self, audio: bytes, samples, language: str = "auto", partial: bool = False) -> SpeechResult:
        """`language` is auto, en or ur. A partial reading, made while counsel is still speaking, is dropped when the
        recogniser is busy: the next one has more to say."""
        started = time.perf_counter()
        if self.settings.voice_stt_url and time.monotonic() >= self._gpu_rests_until:
            mine = None
            try:
                if partial or language == "ur" or not self.loaded:
                    return self._gpu(audio, samples, language, partial, started)
                asked = self._sending.submit(self._gpu, audio, samples, language, partial, started)
                try:
                    return asked.result(LATE_SECONDS)
                except Late:
                    mine = self._local(samples, language, partial, started)
                    if mine.language == "en" and mine.text and not asked.done():
                        return mine
                    return asked.result()
            except _FAILED:
                self._gpu_rests_until = time.monotonic() + REST_SECONDS
                if mine is not None:
                    return mine
        return self._local(samples, language, partial, started)

    def _gpu(self, audio: bytes, samples, language: str, partial: bool, started: float) -> SpeechResult:
        headers = {}
        if self.settings.voice_stt_token:
            headers["Authorization"] = f"Bearer {self.settings.voice_stt_token}"

        def send(content: bytes, kind: str) -> httpx.Response:
            return httpx.post(self.settings.voice_stt_url.rstrip("/") + "/transcribe", params={"language": language, "partial": int(partial)},
                              content=content, headers={**headers, "Content-Type": kind}, timeout=httpx.Timeout(4 if partial else 12, connect=2))
        response = None
        if self._gpu_opens_packed and samples is not None:
            response = send(packed(samples), "audio/ogg")
            self._gpu_opens_packed = response.status_code != 422
        if response is None or response.status_code == 422:
            response = send(audio, "audio/wav")
        response.raise_for_status()
        body = response.json()
        return SpeechResult(str(body["text"]).strip(), "ur" if body["language"] == "ur" else "en", "gpu", time.perf_counter() - started)

    def _local(self, samples, language: str, partial: bool, started: float) -> SpeechResult:
        model = self.model()
        if not self._use.acquire(blocking=not partial):
            return SpeechResult("", language if language != "auto" else "en", "busy", time.perf_counter() - started)
        try:
            text, language = read_words(model, samples, language, self.settings.voice_stt_court_words)
        finally:
            self._use.release()
        return SpeechResult(text, language, "local", time.perf_counter() - started)


# ---- what counsel or the Judge calls out -----------------------------------------------------------------------------------

_OBJECTION = re.compile(r"\bobject(?:ion|ed|s)?\b|اعتراض|\ba+i?t+[ei]?raa?[zs]\b", re.I)
# Each ground as counsel says it in English, in Urdu and in Urdu written in Latin letters: the words on the screen's own buttons
# and the usual ways round them ("the question suggests the answer", "it is only a guess").
_GROUND_WORDS = (
    ("BEYOND_SCOPE", r"beyond (?:the )?(?:scope|cross)|new matter|outside the scope|جرح (?:سے|کے) (?:باہر|دائرے)|جرح میں (?:نہیں|یہ بات نہیں)|\bjirah se bahar"),
    ("INADMISSIBLE", r"inadmiss|not admissible|barred|confession to (?:the |a )?police|نا ?قابلِ? ?قبول|قابلِ? ?قبول نہیں|\bna ?qabil ?e? qabool|qabil ?e? qabool nah"),
    ("ARGUMENTATIVE", r"argumentative|badger|harass|insult|تنگ کر|ہراساں|توہین|بے ?عزتی|\btang kar|harasa+n|tau?heen"),
    ("LEADING", r"\bleading\b|leads? the witness|leading question|جواب سُ?جھا|لیڈنگ|منہ میں الفاظ|\bjawab su?jh|mu+n?h me[in]n? alfaz"),
    ("HEARSAY", r"hear\s?say|here\s?say|سنی ?سنائی|ہیئر ?سے|ہیر ?سے|\bsuni ?sunn?ai"),
    ("SPECULATION", r"speculat|\bguess|calls for (?:an )?opinion|قیاس|اندازہ|اندازے|\bqay?ias|\bqayas|\bandaz[ae]"),
    ("IRRELEVANT", r"irrelevan|not relevant|relevance|غیر ?متعلق|تعلق نہیں|\bgh?air ?muta+l+iq|ta+l+uq nah"))
# A refusal is looked for first: "not sustained" and "منظور نہیں" hold the word they refuse.
_RULINGS = (("OVERRULED", r"\bover\s?rul|\bnot sustained|\bmustarad\b|\bna ?manzoo?r\b|\bmanzoo?r nah|مسترد|خارج|نا ?منظور|(?:منظور|برقرار) نہیں"),
            ("SUSTAINED", r"\bsustain|\bmanzoo?r\b|\bbar\s?qarar\b|منظور|برقرار"),
            ("STRIKE", r"\bstrike|struck|\bhazaf\b|حذف"), ("DISALLOWED", r"\bdisallow|not allowed|\bijaz(?:at|t) nah|اجازت نہیں"))
CALL_WORDS = 14   # a call is short; a longer line that happens to say "objection" is a submission


def spoken_call(text: str, judge: bool = False, ground: bool = False) -> str:
    """The objection a line raises ("Objection, my Lord, hearsay" -> HEARSAY) or, for the Judge, the ruling it gives; '' when
    it is neither. "OBJECTION" alone means counsel objected and named no ground, so the player is asked for one;
    `ground` reads the answer to that, which need not say "objection" again."""
    if not text.strip() or len(text.split()) > CALL_WORDS:
        return ""
    line = f"{text} {gloss(text)}"
    if judge:
        return next((name for name, pattern in _RULINGS if re.search(pattern, line, re.I)), "")
    if not ground and not _OBJECTION.search(line):
        return ""
    return next((name for name, pattern in _GROUND_WORDS if re.search(pattern, line, re.I)), "" if ground and not _OBJECTION.search(line) else "OBJECTION")
