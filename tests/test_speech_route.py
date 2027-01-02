"""D-437: a question asked aloud becomes words in the box, and leaves no trace on the server."""
from __future__ import annotations

import io
import json
import urllib.error

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from nizam.api import speech as routes
from nizam.inference import speech


def client(read=None, down=lambda kind: None):
    app = FastAPI()
    routes.register(app, read or (lambda audio, kind, language: {"text": "kya", "language": "ur"}), down)
    return TestClient(app)


def test_the_words_and_their_language_come_back():
    asked = []
    c = client(lambda *a: asked.append(a) or {"text": "کیا مالک مکان مجھے نکال سکتا ہے؟", "language": "ur"})
    r = c.post("/v1/speech?language=ur", content=b"OggS..", headers={"content-type": "audio/ogg"})
    assert r.json() == {"text": "کیا مالک مکان مجھے نکال سکتا ہے؟", "language": "ur"}
    assert asked == [(b"OggS..", "audio/ogg", "ur")]


def test_what_cannot_be_taken_is_said_plainly(monkeypatch):
    def refuses(error):
        def read(*_):
            raise error
        return read
    wav = {"content-type": "audio/wav"}
    assert client().post("/v1/speech", content=b"x", headers={"content-type": "video/mp4"}).status_code == 415
    assert client().post("/v1/speech", content=b"", headers=wav).status_code == 422
    assert client(refuses(speech.Unreadable("x"))).post("/v1/speech", content=b"x", headers=wav).status_code == 422
    r = client(refuses(OSError("tunnel http://10.0.0.1 is gone"))).post("/v1/speech", content=b"x", headers=wav)
    assert r.status_code == 503 and r.json()["detail"]["which"] == "speech" and "10.0.0.1" not in r.text
    monkeypatch.setattr(routes, "LARGEST", 10)
    assert client().post("/v1/speech", content=b"x" * 11, headers=wav).status_code == 413


def test_the_app_is_told_whether_to_offer_the_microphone():
    assert client().get("/v1/speech").json() == {"available": True}
    assert client(down=lambda kind: "no reply").get("/v1/speech").json() == {"available": False}


def test_the_recogniser_is_asked_with_its_token_and_its_failures_are_told_apart(monkeypatch):
    seen = {}

    def opened(req, timeout):
        seen.update(url=req.full_url, auth=req.get_header("Authorization"), body=req.data)
        return io.BytesIO(json.dumps({"text": " Can he evict me? ", "language": "en", "seconds": .4}).encode())
    monkeypatch.delenv("NIZAM_SPEECH_URL", raising=False)
    with pytest.raises(OSError):
        speech.read(b"a", "audio/wav", opened=opened)
    monkeypatch.setenv("NIZAM_SPEECH_URL", "http://gpu.invalid/")
    monkeypatch.setenv("NIZAM_SPEECH_TOKEN", "t")
    assert speech.read(b"a", "audio/wav", opened=opened) == {"text": "Can he evict me?", "language": "en"}
    assert seen == {"url": "http://gpu.invalid/transcribe?language=auto&partial=0", "auth": "Bearer t", "body": b"a"}

    def fails(code):
        def go(req, timeout):
            raise urllib.error.HTTPError(req.full_url, code, "x", {}, None)
        return go
    with pytest.raises(speech.Unreadable):
        speech.read(b"a", "audio/wav", opened=fails(422))
    with pytest.raises(OSError) as down:
        speech.read(b"a", "audio/wav", opened=fails(502))
    assert not isinstance(down.value, ValueError)
