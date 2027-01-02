"""D-450: does reading the reranker's sections in a different packing move any gate decision? Golden DEV only (INV-2: the
threshold never moves, so every decision must stand before a new packing is served).

    record  OUT.jsonl            every dev case through the live path (NIZAM_GPU_* as the API has them): the slate, each
                                 call the reranker answered with its scores, and the gate's decision. Resumes.
    pairs   OUT.jsonl PAIRS.json the calls as tools/kaggle/rerank_packing.py reads them, for a private session
    compare OUT.jsonl WAY SCORES.jsonl...   the same slates reranked with WAY's scores, decision against decision

A call the replay needs and the recording lacks (another law chosen for the within-law pass) is listed as missing, never
scored as something else. OUT holds slates and scores, no gold.
"""
from __future__ import annotations

import base64
import copy
import hashlib
import json
import pickle
import queue
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "evals")]

DEPTH = 50


def key(q: str, passages: list[str]) -> str:
    return hashlib.sha256(json.dumps([q, passages], ensure_ascii=False).encode()).hexdigest()[:24]


class Recorder:
    def __init__(self, inner, lane):
        self.inner, self.info, self.calls, self.lane = inner, inner.info, [], lane

    def score(self, q, passages):
        t = time.perf_counter()
        s = [float(x) for x in self.inner.score(q, passages, lane=self.lane)]
        self.calls.append(dict(key=key(q, passages), q=q, p=passages, s=s, sec=round(time.perf_counter() - t, 2)))
        return s


class Missing(Exception):
    pass


class Replayed:
    def __init__(self, info, scores: dict):
        self.info, self.scores = info, scores

    def score(self, q, passages, **kw):
        k = key(q, passages)
        if k not in self.scores:
            raise Missing(k)
        return self.scores[k]


def decision(r) -> dict:
    from nizam.retrieval import gate as G
    out = G.gate(r)
    grounded = isinstance(out, G.GroundingContext)
    return dict(answer=grounded, code=None if grounded else out.code, p=(out.gate or {}).get("p"), tau=(out.gate or {}).get("tau"),
                bundle=[c.unit_id for c in r.candidates[:G.BUNDLE]], top50=[c.unit_id for c in r.candidates[:DEPTH]], degraded=r.degraded)


def record(out: Path) -> None:
    from gate_features import all_cases
    from nizam.retrieval import gate as G
    from nizam.retrieval.candidates import candidates
    from nizam.retrieval.query import parse
    from nizam.retrieval.rerank import SLATE_WINDOWS, _load, rerank
    from nizam.storage.lexical import Filters
    done = {json.loads(x)["case"] for x in open(out, encoding="utf-8")} if out.exists() else set()
    lock, live, t0 = threading.Lock(), _load("gpu"), time.time()
    lanes: queue.Queue = queue.Queue()                       # D-388: the live session's two copies, one to each worker
    for lane in (None, "second"):
        lanes.put(lane)

    def one(d) -> None:
        j = d["scope"]["jurisdiction"]
        f = Filters(as_of=date.fromisoformat(d["scope"]["asOf"]), jurisdictions=("fed",) if j in ("fed", "foreign") else (j, "fed"))
        spec = parse(d["question"]["text"])
        row = dict(case=d["caseId"], expected=d["expectedOutcome"])
        veto = G.pre_veto(spec, f)
        if veto:
            row["veto"] = str(veto)[:200]                    # decided before any search: no reranker is read
        else:
            r = candidates(spec, f, DEPTH, windows=SLATE_WINDOWS["gpu"])
            if r.degraded:
                raise RuntimeError(f"slate {r.degraded}")
            row["slate"] = base64.b64encode(pickle.dumps(r)).decode()
            lane = lanes.get()
            try:
                rec = Recorder(live, lane)
                got = rerank(copy.deepcopy(r), reranker=rec)
            finally:
                lanes.put(lane)
            if got.degraded:
                raise RuntimeError(f"rerank {got.degraded} {got.trace.get('degraded_stages')}")
            row |= dict(calls=rec.calls, served=decision(got))
        with lock, open(out, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            done.add(d["caseId"])
            if len(done) % 10 == 0:
                print(len(done), "cases", round(time.time() - t0), "s", flush=True)

    def safe(d) -> None:
        for _ in range(2):
            try:
                return one(d)
            except Exception as exc:                          # noqa: BLE001 -- printed; the next run takes it up again
                print(d["caseId"], type(exc).__name__, str(exc)[:200], flush=True)

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(safe, [d for d in all_cases("dev") if d["caseId"] not in done]))
    print("recorded", len(done))


def pairs(rows: Path, out: Path) -> None:
    from types import SimpleNamespace

    from nizam.inference.reranker import qwen_document
    cfg = json.loads(Path("/mnt/e/nizam-data/models/reranker-gpu-nf4/reranker.json").read_text(encoding="utf-8"))
    ins, got = SimpleNamespace(instruction=cfg["instruction"]), {}
    for line in open(rows, encoding="utf-8"):
        for c in json.loads(line).get("calls") or []:
            got.setdefault(c["key"], dict(id=c["key"], q=c["q"], texts=[qwen_document(ins, c["q"], p) for p in c["p"]]))
    out.write_text(json.dumps(list(got.values()), ensure_ascii=False), encoding="utf-8")
    print(len(got), "calls", sum(len(x["texts"]) for x in got.values()), "sections", out.stat().st_size // 1024, "KB")


def compare(rows: Path, way: str, files: list[Path]) -> int:
    from gate_features import all_cases, label_and_hits
    from nizam.retrieval.rerank import _load, rerank
    from nizam.storage.db import connect
    gold = {d["caseId"]: d for d in all_cases("dev")}
    scores = {}
    for f in files:
        for line in open(f, encoding="utf-8"):
            r = json.loads(line)
            if r["way"] == way:
                scores[r["q"]] = r["scores"]
    n = dict(cases=0, vetoed=0, same_decision=0, moved=0, same_bundle=0, same_ten=0, missing=0, replay_differs=0,
             needed_found_before=0, needed_found_after=0)
    worst = 0.0
    info = _load("gpu").info
    for line in open(rows, encoding="utf-8"):
        c = json.loads(line)
        n["cases"] += 1
        if "veto" in c:
            n["vetoed"] += 1
            continue
        slate = pickle.loads(base64.b64decode(c["slate"]))   # our own file, written by record() above
        was = rerank(copy.deepcopy(slate), reranker=Replayed(info, {x["key"]: x["s"] for x in c["calls"]}))
        again = decision(was)
        if (again["answer"], again["code"], again["bundle"]) != (c["served"]["answer"], c["served"]["code"], c["served"]["bundle"]):
            n["replay_differs"] += 1                          # the comparison itself would not be sound
            print("REPLAY DIFFERS", c["case"])
        try:
            now = rerank(copy.deepcopy(slate), reranker=Replayed(info, scores))
            new = decision(now)
        except Missing as exc:
            n["missing"] += 1
            print("MISSING", c["case"], exc)
            continue
        old = c["served"]
        same = (new["answer"], new["code"]) == (old["answer"], old["code"])
        n["same_decision"] += same
        n["same_bundle"] += new["bundle"] == old["bundle"]
        n["same_ten"] += set(new["bundle"]) == set(old["bundle"])
        with connect() as conn, conn.cursor() as cur:                            # the needed sections among the ten the writer is given
            cur.execute("SELECT id::text, path::text FROM provision WHERE id = ANY(%s::uuid[])",
                        ([x.unit_id for x in was.candidates + now.candidates],))
            paths = dict(cur.fetchall())
        b, a = (label_and_hits(gold[c["case"]], x, paths)[0] for x in (was, now))
        n["needed_found_before"] += b
        n["needed_found_after"] += a
        if set(new["bundle"]) != set(old["bundle"]) or a != b:
            print("TEN", c["case"], "needed", b, "->", a, "left at", [old["bundle"].index(u) + 1 for u in old["bundle"] if u not in new["bundle"]],
                  "joined at", [new["bundle"].index(u) + 1 for u in new["bundle"] if u not in old["bundle"]])
        if new["p"] is not None and old["p"] is not None:
            worst = max(worst, abs(new["p"] - old["p"]))
        if not same:
            n["moved"] += 1
            print("MOVED", c["case"], c["expected"], {k: old[k] for k in ("answer", "code", "p")}, "->", {k: new[k] for k in ("answer", "code", "p")})
    print(json.dumps(n | {"way": way, "largest_change_in_p": round(worst, 4)}))
    return 0 if not (n["moved"] or n["missing"] or n["replay_differs"]) else 1


if __name__ == "__main__":
    what, a = sys.argv[1], [Path(x) for x in sys.argv[2:]]
    if what == "record":
        record(a[0])
    elif what == "pairs":
        pairs(a[0], a[1])
    elif what == "compare":
        raise SystemExit(compare(a[0], sys.argv[3], a[2:]))
    else:
        raise SystemExit(__doc__)
