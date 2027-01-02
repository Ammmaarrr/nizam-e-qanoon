"""Asking by voice (D-437; docs/08 §7, docs/13 §10): a recording in, the words out, for the reader to check and send.

    GET  /v1/speech    {"available": bool}: whether a recogniser answers now, so the app offers the microphone or does not
    POST /v1/speech    the recording as the body -> {"text", "language"}

The words go back into the question box and nowhere else: this route asks nothing and answers nothing, so a misheard
question is the reader's to correct before anything is searched. The recording and the words are never stored or logged
(docs/11: a voice question is someone describing a legal problem aloud). A recogniser that is down is said to be; no
other is used in its place (D-364).
"""
from __future__ import annotations

from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from nizam.inference import liveness, speech

LARGEST = 4 * 1024 * 1024          # two minutes of the app's largest form (16 kHz WAV); it records one at most
KINDS = ("audio/ogg", "audio/wav")
DOWN = dict(code="MODELS_UNAVAILABLE", which="speech", model="the speech recogniser",
            message="Your question cannot be taken by voice right now. Please type it.")


def register(app: FastAPI, read=speech.read, down=liveness.down) -> None:
    @app.get("/v1/speech")
    def available() -> dict:
        return {"available": down("speech") is None}

    @app.post("/v1/speech")
    async def words(request: Request, language: Literal["auto", "en", "ur"] = "auto") -> dict:
        kind = request.headers.get("content-type", "").split(";")[0].strip().lower()
        if kind not in KINDS:
            raise HTTPException(415, "Send the recording as Ogg Opus or WAV.")
        audio = b""
        async for piece in request.stream():       # refused as it passes the limit, not after all of it has been held
            audio += piece
            if len(audio) > LARGEST:
                raise HTTPException(413, "The recording is too long. Keep a question under a minute.")
        if not audio:
            raise HTTPException(422, "The recording was empty.")
        try:
            heard = await run_in_threadpool(read, audio, kind, language)
        except speech.Unreadable:
            raise HTTPException(422, "The recording could not be read. Please try again.") from None
        except OSError:
            raise HTTPException(503, DOWN) from None
        liveness.seen("speech")
        return heard
