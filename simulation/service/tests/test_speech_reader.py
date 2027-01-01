"""A hearing hears English and Urdu without being told which comes next, and a call from the bar is taken at once (D-431)."""
import io
import json
import threading
import wave

import httpx
import numpy as np
import pytest
from fastapi.testclient import TestClient

from service.app import speech_reader
from service.app.config import Settings
from service.app.main import create_app
from service.app.speech_reader import SpeechReader, SpeechResult, sounds_empty, spoken_call
from service.app.speech_server import COURT_WORDS, heard_language, read_words
from service.app.voice import LocalVoiceService


def _wav(seconds=1.0) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as wav:
        wav.setnchannels(1); wav.setsampwidth(2); wav.setframerate(16000); wav.writeframes(b"\0\0" * int(16000 * seconds))
    return out.getvalue()


@pytest.mark.parametrize("scores,language", [({"en": .6, "ur": .2}, "en"), ({"hi": .5, "ur": .3, "en": .1}, "ur"), ({"en": .4, "ur": .2, "hi": .15, "pa": .1}, "ur")])
def test_hindi_punjabi_and_sindhi_are_heard_as_urdu(scores, language):
    assert heard_language(scores) == language


@pytest.mark.parametrize("line,call", [
    ("Objection, my Lord. Leading.", "LEADING"), ("Objection! Hearsay, my lord.", "HEARSAY"), ("I object, that is speculation.", "SPECULATION"),
    ("Objection, irrelevant.", "IRRELEVANT"), ("My Lord, objection, my friend is badgering the witness.", "ARGUMENTATIVE"),
    ("Objection, beyond the scope of cross.", "BEYOND_SCOPE"), ("Objection. That is inadmissible.", "INADMISSIBLE"), ("Objection, my Lord.", "OBJECTION"),
    ("اعتراض ہے جناب، یہ سنی سنائی بات ہے۔", "HEARSAY"), ("اعتراض، غیر متعلقہ سوال ہے۔", "IRRELEVANT"), ("Janab aitraz hai, yeh suni sunai baat hai.", "HEARSAY"),
    ("Did you see his face?", ""), ("You heard that from your husband, didn't you?", ""), ("", ""),
    ("My Lord, the objection taken by my learned friend was rightly overruled because the matter was introductory and undisputed throughout.", ""),
])
def test_an_objection_called_out_is_understood(line, call):
    assert spoken_call(line) == call


@pytest.mark.parametrize("line,call", [("Sustained.", "SUSTAINED"), ("Overruled. The witness may answer.", "OVERRULED"), ("Strike that from the record.", "STRIKE"),
                                       ("I disallow the question.", "DISALLOWED"), ("اعتراض مسترد کیا جاتا ہے۔", "OVERRULED"), ("What light was there at the gate?", "")])
def test_a_ruling_called_out_is_understood(line, call):
    assert spoken_call(line, judge=True) == call


@pytest.mark.parametrize("line,call", [("Leading.", "LEADING"), ("It is hearsay, my Lord.", "HEARSAY"), ("My Lord.", ""), ("سنی سنائی بات", "HEARSAY"), ("Objection.", "OBJECTION")])
def test_the_ground_given_when_the_court_asks_for_one(line, call):
    assert spoken_call(line, ground=True) == call


def test_what_a_recogniser_writes_for_silence_is_not_speech():
    assert all(sounds_empty(text) for text in ("", " . ", "Thank you.", "Thanks for watching!", "شکریہ"))
    assert not any(sounds_empty(text) for text in ("Thank you, my Lord. No further questions.", "Leading.", "نہیں"))


class _Local(SpeechReader):
    calls = 0

    def _local(self, samples, language, partial, started):
        self.calls += 1
        return SpeechResult("from this machine", "en", "local", 0.0)


def test_the_gpu_is_used_when_it_answers_and_left_alone_when_it_does_not(monkeypatch):
    reader, tried = _Local(Settings(voice_stt_url="http://gpu.invalid", voice_stt_token="t")), []

    def post(url, **kwargs):
        tried.append((url, kwargs["params"], kwargs["headers"]["Authorization"]))
        return httpx.Response(200, json={"text": " کیا آپ نے دیکھا؟ ", "language": "ur"}, request=httpx.Request("POST", url))
    monkeypatch.setattr(speech_reader.httpx, "post", post)
    result = reader.read(_wav(), None)
    assert (result.text, result.language, result.engine) == ("کیا آپ نے دیکھا؟", "ur", "gpu")
    assert tried == [("http://gpu.invalid/transcribe", {"language": "auto", "partial": 0}, "Bearer t")]

    def down(url, **kwargs):
        tried.append(url)
        raise httpx.ConnectError("no route")
    monkeypatch.setattr(speech_reader.httpx, "post", down)
    assert [reader.read(_wav(), None).engine for _ in range(3)] == ["local"] * 3
    assert len(tried) == 2                                                    # one failed try, then it rests


def test_the_recording_travels_compressed_and_an_older_server_still_gets_a_wav(monkeypatch):
    from service.app.speech_server import read_audio
    samples = (np.sin(np.arange(32000) * 2 * np.pi * 220 / 16000) * .4).astype(np.float32)
    opened = read_audio(speech_reader.packed(samples))
    assert abs(opened.size - samples.size) < 1600 and abs(float(np.abs(opened).mean()) - float(np.abs(samples).mean())) < .05
    with pytest.raises(ValueError):
        read_audio(b"OggS and nothing more")
    sent = []

    def old(url, content, headers, **kwargs):
        sent.append(headers["Content-Type"])
        ok = headers["Content-Type"] == "audio/wav"
        return httpx.Response(200 if ok else 422, json={"text": "Yes.", "language": "en"}, request=httpx.Request("POST", url))
    monkeypatch.setattr(speech_reader.httpx, "post", old)
    reader = _Local(Settings(voice_stt_url="http://gpu.invalid"))
    assert [reader.read(_wav(), samples).text for _ in range(2)] == ["Yes.", "Yes."]
    assert sent == ["audio/ogg", "audio/wav", "audio/wav"]                    # it is told once


def test_a_late_gpu_does_not_hold_up_english_and_urdu_waits_for_it(monkeypatch):
    monkeypatch.setattr(speech_reader, "LATE_SECONDS", .05)
    release = threading.Event()

    def slow(url, **kwargs):
        release.wait(5)
        return httpx.Response(200, json={"text": "جی ہاں۔", "language": "ur"}, request=httpx.Request("POST", url))
    monkeypatch.setattr(speech_reader.httpx, "post", slow)
    reader = _Local(Settings(voice_stt_url="http://gpu.invalid"))
    reader._model = object()
    assert reader.read(_wav(), None).engine == "local" and reader.calls == 1
    monkeypatch.setattr(_Local, "_local", lambda *_: release.set() or SpeechResult("ji haan", "ur", "local", 0.0))
    late = reader.read(_wav(), None)
    assert (late.engine, late.text) == ("gpu", "جی ہاں۔")


def test_a_partial_reading_never_waits_behind_another():
    reader = SpeechReader(Settings())
    reader._model = object()
    reader._use = threading.Lock()
    with reader._use:
        assert reader.read(_wav(), None, partial=True).engine == "busy"


def test_the_route_says_what_was_called_out(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(LocalVoiceService, "transcribe", lambda self, audio, language=None, partial=False: seen.append((language, partial)) or SpeechResult("Objection, hearsay.", "en", "local", .2))
    with TestClient(create_app(Settings(llm_mode="scripted", voice_warm_on_start=False, trial_runtime_dir=tmp_path / "t", monitor_dir=tmp_path / "m"))) as client:
        send = lambda query="": client.post("/voice/stt" + query, content=_wav(), headers={"content-type": "audio/wav"})
        assert send().json() == {"text": "Objection, hearsay.", "script": "Objection, hearsay.", "language": "en", "engine": "local", "seconds": .2, "call": "HEARSAY"}
        assert send("?partial=true&language=ur").json()["call"] == ""
        assert send("?language=fr").status_code == 422
        assert seen == [(None, False), ("ur", True)]


def test_the_gpu_server_hears_the_language_and_asks_for_its_token(speech):
    import hashlib
    from service.app.speech_server import COURT_WORDS, create_app as speech_app
    model = _Whisper("گواہ نے دیکھا۔", language="ur")
    with TestClient(speech_app(model, token_sha256=hashlib.sha256(b"key").hexdigest())) as client:
        send = lambda body, **headers: client.post("/transcribe", content=body, headers=headers)
        assert send(_wav()).status_code == 401
        body = send(_wav(), authorization="Bearer key").json()
        assert (body["text"], body["language"]) == ("گواہ نے دیکھا۔", "ur")
        assert model.asked == [("ur", COURT_WORDS["ur"])]
        assert send(b"RIFF", authorization="Bearer key").status_code == 422
        assert send(_wav(.05), authorization="Bearer key").json()["text"] == "" and len(model.asked) == 1


def test_the_gpu_server_passes_on_a_request_for_the_live_voice_and_nothing_more_than_it_needs(monkeypatch):
    import hashlib
    from service.app import speech_server
    asked = []
    monkeypatch.setattr(speech_server.urllib.request, "urlopen", lambda request, timeout: asked.append((request.full_url, json.loads(request.data))) or io.BytesIO(b'{"tokens": [151669, 5]}'))
    key, token = {"authorization": "Bearer key"}, hashlib.sha256(b"key").hexdigest()
    with TestClient(speech_server.create_app(None, token_sha256=token, voice="http://127.0.0.1:8092")) as client:
        assert client.post("/completion", json={"prompt": "x"}).status_code == 401 and client.get("/health", headers=key).json()["voice"]
        reply = client.post("/completion", headers=key, json={"prompt": "x", "seed": 7, "n_predict": 99999, "slot_id": 3, "return_tokens": False})
        assert reply.json() == {"tokens": [151669, 5]}
        assert client.post("/completion", headers=key, json={"prompt": ""}).status_code == 422 and client.post("/completion", headers=key, content=b"[]").status_code == 422
    assert asked == [("http://127.0.0.1:8092/completion", {"prompt": "x", "seed": 7, "n_predict": speech_server.MOST_CODES, "return_tokens": True, "cache_prompt": False, "stream": False})]
    with TestClient(speech_server.create_app(None, token_sha256=token)) as client:
        assert client.post("/completion", headers=key, json={"prompt": "x"}).status_code == 404 and not client.get("/health", headers=key).json()["voice"]


class _Whisper:
    """Stands in for the recogniser: counts its encodings, and says what it is told to for each prompt."""
    def __init__(self, with_hint: str, without: str = "", language: str = "en") -> None:
        self.encodings, self.asked, self.prompts, self.texts, self.language = 0, [], [], {True: with_hint, False: without}, language

    def feature_extractor(self, samples):
        return np.zeros((80, 11), dtype=np.float32) + samples.size

    def encode(self, features):
        self.encodings += 1
        return "sound"

    def detect_language(self, features):
        self.encode(features)
        return self.language, .9, [(self.language, .9), ("en" if self.language != "en" else "fr", .1)]

    def transcribe(self, samples, language, initial_prompt, **_):
        self.encode(self.feature_extractor(samples)[..., :-1])
        self.prompts.append(bool(initial_prompt))
        self.asked.append((language, initial_prompt))
        return iter([type("Segment", (), {"text": self.texts[bool(initial_prompt)]})()]), None


@pytest.fixture()
def speech(monkeypatch):
    """The detector says whether there is any speech; what it hears is not under test here."""
    import faster_whisper.vad as vad
    heard = [{"start": 0, "end": 16000}]
    monkeypatch.setattr(vad, "get_speech_timestamps", lambda samples, options=None, **_: list(heard))
    return heard


def test_nothing_is_read_where_nobody_spoke(speech):
    speech.clear()
    model = _Whisper("Objection, leading, hearsay.")
    assert read_words(model, np.zeros(16000, np.float32)) == ("", "en") and model.encodings == 0


def test_a_long_recording_never_asks_the_model_for_more_than_it_can_write():
    """An Urdu recording of eleven seconds or more was refused outright: the hint and the length allowed passed the model's limit."""
    from faster_whisper import WhisperModel
    try:
        model = WhisperModel("base", device="cpu", compute_type="int8", local_files_only=True)
    except Exception:  # noqa: BLE001 - this machine does not hold it
        pytest.skip("the laptop's recogniser is not downloaded here")
    from service.app import speech_server
    for hint in COURT_WORDS.values():
        assert len(model.hf_tokenizer.encode(" " + hint).ids) + speech_server.MOST_TOKENS + 8 <= model.max_length
    noise = np.random.default_rng(1).normal(0, .01, 16000 * 20).astype(np.float32)
    list(model.transcribe(noise, language="ur", initial_prompt=COURT_WORDS["ur"], max_new_tokens=speech_server.MOST_TOKENS, vad_filter=False, temperature=0)[0])


def test_the_language_and_the_words_are_read_from_one_encoding(speech):
    model = _Whisper("اعتراض ہے، جناب والا", language="hi")
    assert read_words(model, np.ones(16000, np.float32)) == ("اعتراض ہے، جناب والا", "ur")   # Urdu heard as Hindi is Urdu
    assert model.encodings == 1


def test_a_reading_that_recites_the_hint_words_is_read_again_without_them(speech):
    model = _Whisper(COURT_WORDS["en"][:80], "The witness left early.")
    assert read_words(model, np.ones(16000, np.float32), "en")[0] == "The witness left early."
    assert model.prompts == [True, False]
    plain = _Whisper("Objection, my Lord. Hearsay.")
    assert read_words(plain, np.ones(16000, np.float32), "en")[0] == "Objection, my Lord. Hearsay." and plain.prompts == [True]

@pytest.mark.parametrize("line, call", [   # each ground in Urdu and Roman Urdu, as the buttons name it and as counsel goes round it
    ('اعتراض ہے جناب والا یہ سوال جواب سجھا رہا ہے', 'LEADING'),
    ('اعتراض، جواب سجھانے والا سوال', 'LEADING'),
    ('aitraaz hai janab, sawal jawab sujha raha hai', 'LEADING'),
    ('اعتراض، لیڈنگ', 'LEADING'),
    ('اعتراض وکیل صاحب گواہ کے منہ میں الفاظ ڈال رہے ہیں', 'LEADING'),
    ('اعتراض، سنی سنائی بات', 'HEARSAY'),
    ('جناب والا اعتراض یہ سنی سنائی بات ہے', 'HEARSAY'),
    ('aitraz, suni sunai baat', 'HEARSAY'),
    ('اعتراض ہیئر سے', 'HEARSAY'),
    ('اعتراض، قیاس آرائی', 'SPECULATION'),
    ('اعتراض ہے یہ محض اندازہ ہے', 'SPECULATION'),
    ('aitraz qayas arai', 'SPECULATION'),
    ('اعتراض، غیر متعلقہ', 'IRRELEVANT'),
    ('اعتراض اس کا مقدمے سے کوئی تعلق نہیں', 'IRRELEVANT'),
    ('aitraz ghair mutaliqa', 'IRRELEVANT'),
    ('اعتراض، تنگ کرنے والا سوال', 'ARGUMENTATIVE'),
    ('اعتراض گواہ کو ہراساں کیا جا رہا ہے', 'ARGUMENTATIVE'),
    ('اعتراض گواہ کی توہین', 'ARGUMENTATIVE'),
    ('اعتراض، ناقابل قبول شہادت', 'INADMISSIBLE'),
    ('اعتراض یہ قابل قبول نہیں', 'INADMISSIBLE'),
    ('aitraz naqabil qabool', 'INADMISSIBLE'),
    ('اعتراض، جرح سے باہر', 'BEYOND_SCOPE'),
    ('اعتراض یہ جرح میں نہیں آیا تھا', 'BEYOND_SCOPE'),
    ('اعتراض ہے جناب والا', 'OBJECTION'),
    ('aitraz hai', 'OBJECTION'),
    ('یہ سنی سنائی بات نہیں تھی میں نے خود دیکھا', ''),
])
def test_every_ground_is_heard_in_urdu(line, call):
    assert spoken_call(line) == call


@pytest.mark.parametrize("line, ruling", [   # a refusal holds the word it refuses
    ('اعتراض منظور ہے', 'SUSTAINED'),
    ('اعتراض برقرار', 'SUSTAINED'),
    ('اعتراض مسترد کیا جاتا ہے', 'OVERRULED'),
    ('اعتراض خارج', 'OVERRULED'),
    ('اعتراض مسترد، گواہ جواب دے', 'OVERRULED'),
    ('نامنظور', 'OVERRULED'),
    ('اسے ریکارڈ سے حذف کیا جائے', 'STRIKE'),
    ('سوال کی اجازت نہیں', 'DISALLOWED'),
    ('aitraz manzoor', 'SUSTAINED'),
    ('namanzoor', 'OVERRULED'),
    ('اعتراض منظور نہیں', 'OVERRULED'),
    ('not sustained', 'OVERRULED'),
])
def test_every_ruling_is_heard_in_urdu(line, ruling):
    assert spoken_call(line, judge=True) == ruling
