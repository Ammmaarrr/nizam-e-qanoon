"""D-450: does the reranker's new reading choose another paragraph of a judgment (nizam/retrieval/precedent.py,
choose_paragraphs)? The same candidates are put to a service that reads the old way and to one that reads the new way.

    python evals/chooser_packed_check.py OUT.jsonl OLD_URL OLD_TOKEN_FILE NEW_URL NEW_TOKEN_FILE [HOW_MANY]

Golden DEV questions only; the encoder is the one the environment names. A token file is a session's connection file. Resumes.
"""
from __future__ import annotations

import json
import os
import queue
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "evals")]


def questions() -> list[tuple[str, str]]:
    from gate_features import all_cases
    dev = set(json.loads((ROOT / "evals/golden/split-precedent-v1.json").read_text(encoding="utf-8"))["dev"])
    out = []
    for f in sorted((ROOT / "evals/golden").glob("golden-pk-v1-precedent*.draft.jsonl")):
        for d in map(json.loads, open(f, encoding="utf-8")):
            q = d.get("question")
            if d["caseId"] in dev and q:
                out.append((d["caseId"], q["text"] if isinstance(q, dict) else q))
    return out + [(d["caseId"], d["question"]["text"]) for d in all_cases("dev") if d["expectedOutcome"] == "answer"]


def service(url: str, token_file: str):
    from nizam.inference.reranker import RemoteReranker
    os.environ["NIZAM_GPU_TOKEN"] = json.loads(Path(token_file).read_text(encoding="utf-8"))["token"]
    return RemoteReranker(url=url)


class Lane:
    """one service on one lane, its token its own: the two services do not share one"""
    supports_lane = False

    def __init__(self, rr, token_file, lane):
        self.rr, self.info, self.lane = rr, rr.info, lane
        self.token = json.loads(Path(token_file).read_text(encoding="utf-8"))["token"]
        self.last = None

    def score(self, question, passages, instruction=None):
        import urllib.request
        from dataclasses import replace

        from nizam.inference.reranker import qwen_document
        info = replace(self.info, instruction=instruction) if instruction else self.info
        body = dict(query=question, texts=[qwen_document(info, question, p) for p in passages], raw_scores=True, truncate=True)
        if self.lane:
            body["lane"] = self.lane
        req = urllib.request.Request(self.rr.url + "/rerank", data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "Authorization": "Bearer " + self.token})
        got = [None] * len(passages)
        for r in json.loads(urllib.request.urlopen(req, timeout=180).read()):
            got[r["index"]] = float(r["score"])
        self.last = got
        return got


def main(out: str, old_url: str, old_token: str, new_url: str, new_token: str, many: str = "60") -> None:
    import nizam.retrieval.precedent as P
    keep = os.environ.get("NIZAM_GPU_TOKEN", "")
    old, new = service(old_url, old_token), service(new_url, new_token)
    os.environ["NIZAM_GPU_TOKEN"] = keep                       # the encoder's own
    print("old", old.packing, "new", new.packing, flush=True)
    done = {json.loads(x)["case"] for x in open(out, encoding="utf-8")} if Path(out).exists() else set()
    lanes: queue.Queue = queue.Queue()
    for lane in (None, "second"):
        lanes.put(lane)
    choose, held, lock = P.choose_paragraphs, threading.local(), threading.Lock()

    def both(conn, question, best, qbits, reranker, trace):
        a, b = Lane(old, old_token, held.lane), Lane(new, new_token, held.lane)
        ta, tb = {}, {}
        one, two = choose(conn, question, best, qbits, a, ta), choose(conn, question, best, qbits, b, tb)
        if not (ta["paragraph_chooser"]["used"] and tb["paragraph_chooser"]["used"]):
            raise RuntimeError(f"{ta} {tb}")
        held.row = dict(judgments=len(one), other=[[str(j), str(one[j][0]), str(two[j][0])] for j in one if str(one[j][0]) != str(two[j][0])],
                        pairs=len(a.last), diff=max(abs(x - y) for x, y in zip(a.last, b.last)),
                        ms=[ta["paragraph_chooser"]["ms"], tb["paragraph_chooser"]["ms"]])
        return one
    P.choose_paragraphs = both

    def run(item) -> None:
        case, q = item
        held.lane, held.row = lanes.get(), None
        try:
            P.search(q, as_of=date(2026, 12, 31), paragraph_reranker=old)
            if held.row:
                with lock, open(out, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(dict(case=case) | held.row) + "\n")
        except Exception as exc:                               # noqa: BLE001 -- printed; the next run takes it up again
            print(case, type(exc).__name__, str(exc)[:200], flush=True)
        finally:
            lanes.put(held.lane)

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(run, [x for x in questions() if x[0] not in done][:int(many)]))
    rows = [json.loads(x) for x in open(out, encoding="utf-8")]
    ms = [sorted(r["ms"][i] for r in rows)[len(rows) // 2] for i in (0, 1)]
    print(json.dumps(dict(questions=len(rows), judgments=sum(r["judgments"] for r in rows), other_paragraph=sum(len(r["other"]) for r in rows),
                          questions_touched=sum(bool(r["other"]) for r in rows), largest_score_change=round(max(r["diff"] for r in rows), 4),
                          median_ms=dict(old=ms[0], new=ms[1]))))


if __name__ == "__main__":
    main(*sys.argv[1:])
