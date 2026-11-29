"""gen_smoke_export.py OUT : the generator smoke test's inputs (D-203), built from the real pipeline.

Invented questions (never golden cases) go through retrieve() on the CPU profile; each passing context becomes a packet
and the exact prompt nizam.generation.prompt compiles (policy /2, schema nizam.draft/2). OUT holds:
  prompts.json   [{request_id, question, messages, json_schema (as the adapter inlines it), prompt_sha256, packet}]
  manifest.json  {revision, policy, schema, count, built}
The packets are statute text (public law) and invented questions only: no judgment text (no Supreme Court text, D-144),
no user data. Grading happens locally (tools/kaggle/gen_smoke_grade.py), through the real T0, renderer and T1.
"""
from __future__ import annotations

import json
import os
import subprocess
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

QUESTIONS = [   # (question, jurisdictions): invented, spread over kinds of law; none is a golden case
    ("What is the punishment for qatl-i-amd?", ("fed",)),
    ("What is the punishment for a public servant who takes a bribe for an official act?", ("fed",)),
    ("Can my landlord in Lahore evict me for not paying rent?", ("punjab", "fed")),
    ("What is the minimum age of marriage for a girl in Sindh?", ("sindh", "fed")),
    ("What does Article 25 of the Constitution say about equality of citizens?", ("fed",)),
    ("section 302 Pakistan Penal Code", ("fed",)),
    ("Within how many days must an arrested person be produced before a magistrate?", ("fed",)),
    ("Is a husband required to give notice to the Chairman after pronouncing talaq?", ("fed",)),
    ("What is the punishment for cheque dishonour?", ("fed",)),
    ("Can a woman get khula if her husband does not agree?", ("fed",)),
]


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, (q, juris) in enumerate(QUESTIONS, 1):
        ctx = G.retrieve(q, Filters(as_of=date(2026, 11, 30), jurisdictions=juris))
        if not isinstance(ctx, G.GroundingContext):
            print(f"skip (abstained {ctx.code}): {q}")
            continue
        p = from_grounding(ctx)
        req = GenerationRequest(request_id=f"smoke-{i:02d}", task="legal_answer", packet=p)
        pr = compile_prompt(req)
        rows.append(dict(request_id=req.request_id, question=q, messages=list(pr.messages),
                         json_schema=inline_refs(pr.json_schema), prompt_sha256=pr.sha256, packet=to_record(p),
                         prompt_chars=sum(len(m["content"]) for m in pr.messages), items=len(p.items)))
        print(f"ok {req.request_id}: {len(p.items)} items, {rows[-1]['prompt_chars']} chars | {q}")
    rev = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    (out / "prompts.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    from nizam.generation.prompt import EXAMPLE_REPLY
    (out / "example_reply.json").write_text(json.dumps(EXAMPLE_REPLY, ensure_ascii=False), encoding="utf-8")
    (out / "manifest.json").write_text(json.dumps(dict(revision=rev, policy=POLICY_VERSION, count=len(rows),
                                                       built=date.today().isoformat()), indent=1), encoding="utf-8")
    print(f"{len(rows)} prompts -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
