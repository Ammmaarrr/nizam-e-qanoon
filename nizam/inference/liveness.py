"""Is a GPU model server answering right now? Asked before any work is started for a reader (D-427).

With the models off, an answer took 243 s to say so (measured 27 Dec 2026): the local relay sends a failed connection
again for 90 s, and the client then resends once more (D-391). Those waits are right for a reply already under way and
wrong for finding out that nothing is there. So a request first asks each server's own health route:

    down(kind)            None when the server answers, else why not. kind: "search" | "writer" | "speech"
    seen(kind)            a real request just succeeded: no question needed for UP_FOR_S

Two tries, the second started HEDGE_S after the first, because about one request in a hundred stalls in the tunnel
while the next takes a second (D-390). The first good reply wins, and the whole check ends within CHECK_S. Nothing is
used in a model's place (D-364): this only makes the same reply arrive sooner.
"""
from __future__ import annotations

import os
import queue
import threading
import time
import urllib.request

CHECK_S = 8.0          # NIZAM_MODELS_CHECK_S; 0 turns the check off
HEDGE_S = 2.5
UP_FOR_S = 45.0
DOWN_FOR_S = 4.0       # short: a model that comes back is used at the next question
_SERVERS = {"search": ("NIZAM_GPU_ENCODER_URL", "NIZAM_GPU_TOKEN", "/health"),
            "writer": ("NIZAM_WRITER_URL", "NIZAM_WRITER_TOKEN", "/ready"),
            "speech": ("NIZAM_SPEECH_URL", "NIZAM_SPEECH_TOKEN", "/health")}
_STATE: dict = {}
_LOCKS = {k: threading.Lock() for k in _SERVERS}


def _get(url: str, token: str, timeout: float) -> None:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"} if token else {})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        resp.read()


def _ask(url: str, token: str, limit: float, get=_get) -> str | None:
    replies: "queue.Queue" = queue.Queue()

    def one():
        try:
            get(url, token, limit)
            replies.put(None)
        except Exception as exc:                        # noqa: BLE001 -- any failure is "did not answer"
            replies.put(f"{type(exc).__name__}: {exc}")

    end, started, why = time.monotonic() + limit, 0, "no reply"
    failed = 0
    while True:
        if started < 2:
            threading.Thread(target=one, daemon=True, name="models-check").start()
            started += 1
        left = end - time.monotonic()
        if left <= 0:
            return f"no reply within {limit:g} s"
        try:
            got = replies.get(timeout=min(left, HEDGE_S) if started < 2 else left)
        except queue.Empty:
            continue
        if got is None:
            return None
        why, failed = got, failed + 1
        if failed >= 2:
            return why


def seen(kind: str) -> None:
    _STATE[kind] = (time.monotonic(), None)


def down(kind: str, get=_get) -> str | None:
    limit = float(os.environ.get("NIZAM_MODELS_CHECK_S", CHECK_S))
    if limit <= 0:
        return None
    url_env, token_env, path = _SERVERS[kind]
    url = os.environ.get(url_env, "").strip().rstrip("/")
    if not url:
        return "not configured on this host"
    with _LOCKS[kind]:                                  # one check at a time; those waiting read its result
        at, why = _STATE.get(kind, (float("-inf"), None))
        if time.monotonic() - at < (UP_FOR_S if why is None else DOWN_FOR_S):
            return why
        why = _ask(url + path, os.environ.get(token_env, "").strip(), limit, get)
        _STATE[kind] = (time.monotonic(), why)
        return why


def down_all(kinds=("search", "writer")) -> dict:
    """{kind: why} for each server that does not answer, asked at the same time"""
    out: dict = {}
    ts = [threading.Thread(target=lambda k=k: out.__setitem__(k, down(k)), daemon=True) for k in kinds]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    return {k: out[k] for k in kinds if out.get(k)}
