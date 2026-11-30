"""select_examples.py DIR : grade every candidate through the production checks and keep the best (D-207).

Rejection sampling (arXiv 2402.04315: more efficient and effective than RL for attributable text). Every candidate in
DIR/candidates.jsonl is graded by tools/finetune/grading.py: T0 with quotes located, the renderer against the
database, T1, T4 (T2 only with --t2: on the smoke replies it rejected correct claims, a verbatim copy among
them, D-211). Per prompt:
  sft.jsonl    the best CLEAN candidate (verified, every claim passing, resting on a governing or qualifying
               provision): {qid, messages: [system, user, assistant]}, the chat format Unsloth and TRL read; a prompt
               with no clean candidate gives no example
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


def select(prompts: dict, candidates: list[dict], reader, nli=None, t2_calibration=None, forms: dict | None = None
           ) -> tuple[list, list, dict]:
    """Per prompt, the best CLEAN candidate (grading.Grade.clean: verified with every claim passing, resting on a
    governing or qualifying provision). An open question (form "open", D-208) prefers a reply that asks the deciding
    fact or branches on it. nli: run T2 on every candidate (D-211)."""
    by_q = collections.defaultdict(list)
    for c in candidates:
        by_q[c["qid"]].append(c)
    sft, dpo, reasons = [], [], collections.Counter()
    graded = 0
    forms = forms or {}
    for qid, cs in by_q.items():
        p = prompts.get(qid)
        if p is None:
            continue
        packet = from_record(p["packet"])
        scored = []
        for c in cs:
            g = grade(packet, qid, c.get("text") or "", c.get("finish") or "stop", reader, nli, t2_calibration)
            graded += 1
            reasons[g.outcome if not g.verified or g.clean else
                    "VERIFIED_WITH_REJECTED_CLAIM" if g.rejected else
                    "VERIFIED_SCOPE_NOT_NAMED" if g.scope_missing else "VERIFIED_NO_RULE_CITED"] += 1
            scored.append((g, c))
        open_q = forms.get(qid) == "open"
        good = sorted((x for x in scored if x[0].clean),
                      key=lambda x: ((x[0].asks_facts if open_q else 0),) + x[0].score, reverse=True)
        bad = [x for x in scored if not x[0].clean and (x[1].get("text") or "").strip()]
        if not good:
            continue
        best = good[0][1]
        messages = list(p["messages"]) + [{"role": "assistant", "content": best["text"]}]
        sft.append(dict(qid=qid, messages=messages))
        if bad:
            g, c = bad[0]
            why = g.reason or ("; ".join(f"{cid}: {r}" for cid, r in g.rejected) if g.rejected else "no rule cited")
            dpo.append(dict(qid=qid, prompt=list(p["messages"]), chosen=best["text"], rejected=c["text"],
                            rejected_reason=f"{g.outcome}: {why}"[:300]))
    report = dict(prompts_with_candidates=len(by_q), candidates_graded=graded, sft_examples=len(sft),
                  dpo_pairs=len(dpo), yield_rate=round(len(sft) / max(1, len(by_q)), 3), outcomes=dict(reasons),
                  t2=nli is not None)
    return sft, dpo, report


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dir", type=Path)
    ap.add_argument("--t2", action="store_true", help="also run T2 (mDeBERTa NLI); off: it misreads legal exceptions (D-211)")
    a = ap.parse_args()
    from nizam.generation import t2
    from nizam.generation.render import DatabaseReader
    prompts = {json.loads(x)["qid"]: json.loads(x) for x in open(a.dir / "prompts.jsonl", encoding="utf-8")}
    cands = [json.loads(x) for x in open(a.dir / "candidates.jsonl", encoding="utf-8")]
    forms = {json.loads(x)["qid"]: json.loads(x)["form"] for x in open(a.dir / "questions.jsonl", encoding="utf-8")}
    nli = None
    if a.t2:
        from nizam.inference.nli import nli as load_nli
        nli = load_nli()
    sft, dpo, report = select(prompts, cands, DatabaseReader(), nli, t2.calibration() if nli else None, forms)
    for name, rows in (("sft.jsonl", sft), ("dpo.jsonl", dpo)):
        with open(a.dir / name, "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (a.dir / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
