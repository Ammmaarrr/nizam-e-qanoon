"""topup.py : reranker scores are keyed by (question, passage) text, so a corpus change after a slate was scored needs
only the pairs whose passage text changed (D-248). A replayed import that meets a pair without a score falls back to
the unreranked mode, which has no GPU calibration, and the gate refuses it as RETRIEVAL_DEGRADED. Changed text is not the
only way to get there: of hard1's 248 such refusals 202 had the SAME slate once the corpus was at rest (D-253), so an
import must not run while a replay or its refresh is running.

  topup.py need  WORK SRC_PAIRS:SRC_SCORES ...   WORK/rr-kaggle/pairs.jsonl (the slates rebuilt now) minus every pair the
                                                 sources score -> WORK/topup/pairs.jsonl (pids 0..n-1, the Kaggle
                                                 kernel's rule); prints how many are new
  topup.py final WORK SRC_PAIRS:SRC_SCORES ...   WORK/rr-kaggle/scores.npy aligned with WORK/rr-kaggle/pairs.jsonl from
                                                 the union of the sources (the top-up among them); refuses a pair that
                                                 no source scores
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np


def key(q: str, p: str) -> tuple[str, str]:
    return " ".join((q or "").split()), p


def scored(sources: list[str]) -> dict:
    by: dict = {}
    for s in sources:
        pairs, scores = s.split(":")
        sc = np.load(scores)
        for line in open(pairs, encoding="utf-8"):
            r = json.loads(line)
            by[key(r["q"], r["p"])] = float(sc[r["pid"]])
    return by


def main() -> int:
    cmd, work, *sources = sys.argv[1:]
    w = Path(work)
    by = scored(sources)
    rows = [json.loads(x) for x in open(w / "rr-kaggle" / "pairs.jsonl", encoding="utf-8")]
    assert [r["pid"] for r in rows] == list(range(len(rows))), "pairs.jsonl pids must be 0..n-1"
    if cmd == "need":
        new = [r for r in rows if key(r["q"], r["p"]) not in by]
        (w / "topup").mkdir(exist_ok=True)
        with open(w / "topup" / "pairs.jsonl", "w", encoding="utf-8") as f:
            for i, r in enumerate(new):
                f.write(json.dumps(dict(pid=i, q=r["q"], p=r["p"]), ensure_ascii=False) + "\n")
        print(json.dumps(dict(pairs=len(rows), scored=len(rows) - len(new), new=len(new),
                              questions_touched=len({r["q"] for r in new}))))
        return 0
    if cmd == "final":
        missing = [r["pid"] for r in rows if key(r["q"], r["p"]) not in by]
        if missing:
            raise SystemExit(f"{len(missing)} pairs have no score in any source")
        np.save(w / "rr-kaggle" / "scores.npy", np.array([by[key(r["q"], r["p"])] for r in rows], dtype=np.float32))
        print(json.dumps(dict(pairs=len(rows), written=str(w / "rr-kaggle" / "scores.npy"))))
        return 0
    raise SystemExit("usage: topup.py need|final WORK SRC_PAIRS:SRC_SCORES ...")


if __name__ == "__main__":
    raise SystemExit(main())
