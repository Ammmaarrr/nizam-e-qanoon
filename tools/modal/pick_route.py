"""D-423: which published address of a live session to use from this network.

    python tools/modal/pick_route.py urls.json writer|gpu   -> prints the URL; the counts go to stderr

A session publishes its own Modal address and a Cloudflare one. On 27 Dec Modal's reset most connections, so each is
tried TRIES times (a secure connection only: no request, no token) and the one that opens more often is printed;
Modal's on a tie. A quick-tunnel name can take some seconds to appear, so a name that opens nothing is tried again.
"""
from __future__ import annotations

import json
import pathlib
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "ml/courtroom_corpus/kaggle/live_backend"))
import tunnel_relay  # noqa: E402

TRIES = 12


def opens(url: str) -> int:
    edge = tunnel_relay.Edge(urlsplit(url).hostname)

    def one(_):
        try:
            edge.connection(10).close()
            return 1
        except OSError:
            return 0
    with ThreadPoolExecutor(4) as pool:
        return sum(pool.map(one, range(TRIES)))


def pick(urls: list[str], count=opens, sleep=time.sleep) -> tuple[str, list[int]]:
    got = [count(u) for u in urls]
    for _ in range(5):
        if min(got) > 0 or max(got) == TRIES:
            break
        sleep(4)
        got = [n or count(u) for n, u in zip(got, urls)]
    return urls[got.index(max(got))], got


if __name__ == "__main__":
    data, name = json.loads(pathlib.Path(sys.argv[1]).read_text()), sys.argv[2]
    urls = [u for u in (data.get(name), data.get(f"{name}_cf")) if u]
    url, got = pick(urls)
    print(f"{name}: " + ", ".join(f"{urlsplit(u).hostname.split('.', 1)[1]} {n}/{TRIES}" for u, n in zip(urls, got)),
          file=sys.stderr)
    print(url)
