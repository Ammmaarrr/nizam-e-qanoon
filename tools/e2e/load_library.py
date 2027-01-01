"""Many readers at once (D-427): the requests a tap on the library makes, sent together; every refusal is counted.

    python tools/e2e/load_library.py [--url http://127.0.0.1:8080] [--at-once 40 100 200]
"""
import argparse
import json
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

WORDS = ["bail", "rent", "theft", "marriage", "tax", "land", "police", "labour", "company", "evidence", "murder", "wages"]


def get(url):
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            r.read()
            return r.status, time.perf_counter() - t0
    except urllib.error.HTTPError as exc:
        return exc.code, time.perf_counter() - t0
    except OSError as exc:
        return type(exc).__name__, time.perf_counter() - t0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8080")
    ap.add_argument("--at-once", type=int, nargs="+", default=[40, 100, 200])
    a = ap.parse_args()
    laws = [i["id"] for i in json.load(urllib.request.urlopen(f"{a.url}/v1/law/instruments?limit=50"))["items"]]
    for n in a.at_once:
        paths = []
        for i in range(n):
            lid = laws[(i * 7 + n) % len(laws)]
            paths.append([f"/v1/law/instruments/{lid}/sections", f"/v1/law/instruments?q={WORDS[i % 12]}",
                          f"/v1/law/instruments/{lid}", f"/v1/law/search?q={WORDS[(i * 5) % 12]}",
                          f"/v1/law/instruments/{lid}/children"][i % 5])
        t0 = time.perf_counter()
        with ThreadPoolExecutor(n) as pool:
            out = list(pool.map(lambda p: get(a.url + p), paths))
        ms = sorted(round(s * 1000) for _, s in out)
        print(f"{n:>4} at once: {dict(Counter(c for c, _ in out))}  median {ms[n // 2]} ms, "
              f"95% {ms[int(n * .95)]} ms, slowest {ms[-1]} ms, all in {time.perf_counter() - t0:.1f} s", flush=True)


if __name__ == "__main__":
    main()
