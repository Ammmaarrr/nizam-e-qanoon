"""build_prompts.py DIR [--limit N] : each training question through the real retrieve(), as production (D-207).

Reads DIR/questions.jsonl; writes DIR/prompts.jsonl (appending, resumable: a qid already written is skipped), one line
per question whose retrieval passed: {qid, request_id, question, messages, json_schema (inlined, as the adapter sends
it), prompt_sha256, policy, packet}. A question that abstains is recorded in DIR/abstained.jsonl: training answers
only what production would answer. A packet holding a Supreme Court paragraph is refused (its site says ai-train=no,
D-144); statute packets hold none.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("NIZAM_DENSE_PROFILE", "cpu")
os.environ.setdefault("NIZAM_RERANK_PROFILE", "cpu")

from nizam.generation.contracts import GenerationRequest  # noqa: E402
from nizam.generation.packet import from_grounding, to_record  # noqa: E402
from nizam.generation.prompt import POLICY_VERSION, compile_prompt  # noqa: E402
from nizam.generation.providers.openai_compat import inline_refs  # noqa: E402
from nizam.retrieval import gate as G  # noqa: E402
from nizam.storage.lexical import Filters  # noqa: E402


def no_supreme_court_text(packet) -> bool:
    return not any(i.kind == "judgment_paragraph" and dict(i.facts).get("court") == "SC" for i in packet.items)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dir", type=Path)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    done = set()
    for name in ("prompts.jsonl", "abstained.jsonl"):
        p = a.dir / name
        if p.exists():
            done |= {json.loads(x)["qid"] for x in open(p, encoding="utf-8")}
    qs = [json.loads(x) for x in open(a.dir / "questions.jsonl", encoding="utf-8")]
    todo = [q for q in qs if q["qid"] not in done][: a.limit or None]
    kept = abst = 0
    with open(a.dir / "prompts.jsonl", "a", encoding="utf-8") as out, \
            open(a.dir / "abstained.jsonl", "a", encoding="utf-8") as ab:
        for q in todo:
            juris = ("fed",) if q["jurisdiction"] == "fed" else (q["jurisdiction"], "fed")
            ctx = G.retrieve(q["question"], Filters(as_of=date.today(), jurisdictions=juris))
            if not isinstance(ctx, G.GroundingContext):
                ab.write(json.dumps(dict(qid=q["qid"], code=ctx.code)) + "\n")
                abst += 1
                continue
            try:
                packet = from_grounding(ctx)
            except ValueError as exc:       # a passing context L4 cannot take is a production defect: kept for review
                with open(a.dir / "errors.jsonl", "a", encoding="utf-8") as er:
                    er.write(json.dumps(dict(qid=q["qid"], error=str(exc))) + "\n")
                continue
            if not no_supreme_court_text(packet):
                ab.write(json.dumps(dict(qid=q["qid"], code="SUPREME_COURT_TEXT")) + "\n")
                continue
            pr = compile_prompt(GenerationRequest(request_id=q["qid"], task="legal_answer", packet=packet))
            out.write(json.dumps(dict(qid=q["qid"], request_id=q["qid"], question=q["question"],
                                      messages=list(pr.messages), json_schema=inline_refs(pr.json_schema),
                                      prompt_sha256=pr.sha256, policy=POLICY_VERSION, packet=to_record(packet)),
                                 ensure_ascii=False) + "\n")
            out.flush()
            kept += 1
            if kept % 25 == 0:
                print(f"{kept} kept, {abst} abstained", flush=True)
    print(json.dumps(dict(kept=kept, abstained=abst, already=len(done))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
