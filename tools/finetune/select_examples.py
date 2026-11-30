"""select_examples.py DIR : grade every candidate through the production checks and keep the best (D-207).

Rejection sampling (arXiv 2402.04315: more efficient and effective than RL for attributable text). Every candidate in
DIR/candidates.jsonl is graded by tools/finetune/grading.py: T0 with quotes located, the renderer against the
database, T1, T4. Per prompt:
  sft.jsonl    the best VERIFIED candidate: {qid, messages: [system, user, assistant]}, the chat format Unsloth and
               TRL read; a prompt with no verified candidate gives no example
  dpo.jsonl    the chosen (verified) reply against one that failed, with the failure's reason: the optional
               preference round (TrustNLP 2025: preference data improves citation quality)
  report.json  counts, the failure reasons, and how many prompts yielded an example
The lawyer spot-check samples from sft.jsonl before any training (D-187).
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from nizam.generation.packet import from_record  # noqa: E402
from tools.finetune.grading import grade  # noqa: E402


def select(prompts: dict, candidates: list[dict], reader) -> tuple[list, list, dict]:
    by_q = collections.defaultdict(list)
    for c in candidates:
        by_q[c["qid"]].append(c)
    sft, dpo, reasons = [], [], collections.Counter()
    graded = 0
    for qid, cs in by_q.items():
        p = prompts.get(qid)
        if p is None:
            continue
        packet = from_record(p["packet"])
        scored = []
        for c in cs:
            g = grade(packet, qid, c.get("text") or "", c.get("finish") or "stop", reader)
            graded += 1
            reasons[g.outcome] += 1
            scored.append((g, c))
        good = sorted((x for x in scored if x[0].verified), key=lambda x: x[0].score, reverse=True)
        bad = [x for x in scored if not x[0].verified and (x[1].get("text") or "").strip()]
        if not good:
            continue
        best = good[0][1]
        messages = list(p["messages"]) + [{"role": "assistant", "content": best["text"]}]
        sft.append(dict(qid=qid, messages=messages))
        if bad:
            g, c = bad[0]
            dpo.append(dict(qid=qid, prompt=list(p["messages"]), chosen=best["text"], rejected=c["text"],
                            rejected_reason=f"{g.outcome}: {g.reason}"[:300]))
    report = dict(prompts_with_candidates=len(by_q), candidates_graded=graded, sft_examples=len(sft),
                  dpo_pairs=len(dpo), yield_rate=round(len(sft) / max(1, len(by_q)), 3), outcomes=dict(reasons))
    return sft, dpo, report


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dir", type=Path)
    a = ap.parse_args()
    from nizam.generation.render import DatabaseReader
    prompts = {json.loads(x)["qid"]: json.loads(x) for x in open(a.dir / "prompts.jsonl", encoding="utf-8")}
    cands = [json.loads(x) for x in open(a.dir / "candidates.jsonl", encoding="utf-8")]
    sft, dpo, report = select(prompts, cands, DatabaseReader())
    for name, rows in (("sft.jsonl", sft), ("dpo.jsonl", dpo)):
        with open(a.dir / name, "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (a.dir / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
