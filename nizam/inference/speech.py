"""The speech recogniser, reached over HTTP (D-437): the same GPU server the courtroom dictates to (D-431,
simulation/service/app/speech_server.py), which hears English and Urdu and says which it heard.

    NIZAM_SPEECH_URL     the server's base URL (unset: questions are typed on this host)
    NIZAM_SPEECH_TOKEN   its bearer token, optional

A recording passes through and is never written here or there: no file, no database row, no log line.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

TIMEOUT_S = 25.0


class Unreadable(ValueError):
    """the server took the bytes and could not open them as a recording"""


def read(audio: bytes, kind: str, language: str = "auto", opened=urllib.request.urlopen) -> dict:
    """{"text", "language": "en" | "ur"}; text is '' when nobody spoke. OSError when the server does not serve."""
    base = os.environ.get("NIZAM_SPEECH_URL", "").strip().rstrip("/")
    if not base:
        raise OSError("NIZAM_SPEECH_URL is not set: no recogniser on this host")
    headers, token = {"Content-Type": kind}, os.environ.get("NIZAM_SPEECH_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(f"{base}/transcribe?language={language}&partial=0", data=audio, headers=headers)
    try:
        with opened(req, timeout=TIMEOUT_S) as resp:
            body = json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        if exc.code == 422:
            raise Unreadable("the recording could not be opened") from None
        raise OSError(f"the recogniser answered {exc.code}") from None
    except ValueError as exc:
        raise OSError(f"the recogniser's reply was not JSON: {exc}") from None
    return {"text": str(body.get("text") or "").strip(), "language": "ur" if body.get("language") == "ur" else "en"}
