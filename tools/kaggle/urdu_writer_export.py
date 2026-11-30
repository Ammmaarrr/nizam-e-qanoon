"""urdu_writer_export.py OUT : does the writer need an Urdu helper to read the question? (D-215, register C1 test a)

The dev split's Urdu-stratum golden questions that expect an answer go through the real retrieve() once, as asked
(Urdu script or Roman Urdu; CPU profile), the way production searches them. On that SAME packet, two prompts are
compiled: the question as asked ("u-<case>") and the case's English intended meaning ("e-<case>"). Only the question
differs, so a gap in verified answers between the two measures what the writer loses reading Urdu.
OUT/prompts.json holds [{request_id, question, messages, json_schema, prompt_sha256, packet}] for gen_smoke_kernel.py;
OUT/abstained.json the cases whose retrieval abstained (never answered, so never prompted).
Statute text and the golden questions (written by the team, no user data); no judgment text.
"""
from __future__ import annotations

import json
import os
import sys
from dataclasses import replace
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evals"))
os.environ.setdefault("NIZAM_DENSE_PROFILE", "cpu")
os.environ.setdefault("NIZAM_RERANK_PROFILE", "cpu")

from lexical_benchmark import cases  # noqa: E402
from nizam.generation.contracts import GenerationRequest  # noqa: E402
from nizam.generation.packet import from_grounding, to_record  # noqa: E402
from nizam.generation.prompt import compile_prompt  # noqa: E402
from nizam.generation.providers.openai_compat import inline_refs  # noqa: E402
from nizam.retrieval import gate as G  # noqa: E402
from nizam.storage.lexical import Filters  # noqa: E402


def main() -> int:
    """urdu_writer_export.py OUT [--retrieve-with asked|english] [--translations FILE]. 'asked' (default) is
    production; 'english' fetches the evidence with the English meaning, so the test isolates the writer's reading of
    the question: on 30 Nov the CPU gate passed only 3 of the 31 Urdu questions as asked.
    --translations (D-216): a third prompt per case, "t-<case>", asks the author's faithful English translation on the
    same packet (urdu_writer_translations.json), since intendedMeaning is a topic label, not a question"""
    out = Path(sys.argv[1])
    args = sys.argv[2:]
    via = args[args.index("--retrieve-with") + 1] if "--retrieve-with" in args else "asked"
    tr = {}
    if "--translations" in args:
        tr = json.loads(Path(args[args.index("--translations") + 1]).read_text(encoding="utf-8"))
    out.mkdir(parents=True, exist_ok=True)
    rows, abst = [], []
    for d, _ in cases("dev"):
        if d["stratum"] != "urdu":
            continue
        cid, asked = d["caseId"], d["question"]["text"]
        english = d["question"].get("intendedMeaning")
        j = d["scope"]["jurisdiction"]
        f = Filters(as_of=date.fromisoformat(d["scope"]["asOf"]),
                    jurisdictions=("fed",) if j in ("fed", "foreign") else (j, "fed"))
        if not english:
            abst.append(dict(case=cid, code="no English meaning"))
            continue
        ctx = G.retrieve(english if via == "english" else asked, f)
        if not isinstance(ctx, G.GroundingContext):
            abst.append(dict(case=cid, code=getattr(ctx, "code", "no English meaning")))
            continue
        packet = from_grounding(ctx)
        forms = [("u", asked), ("e", english)] + ([("t", tr[cid])] if cid in tr else [])
        for tag, q in forms:
            p = replace(packet, question=q)
            pr = compile_prompt(GenerationRequest(request_id=f"{tag}-{cid}", task="legal_answer", packet=p))
            rows.append(dict(request_id=f"{tag}-{cid}", question=q, script=d["question"].get("script"),
                             messages=list(pr.messages), json_schema=inline_refs(pr.json_schema),
                             prompt_sha256=pr.sha256, packet=to_record(p)))
        print(cid, d["question"].get("script"), "->", len(packet.items), "items", flush=True)
    (out / "prompts.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    (out / "abstained.json").write_text(json.dumps(abst, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(dict(retrieved_with=via, cases=sum(r["request_id"].startswith("u-") for r in rows),
                          prompts=len(rows), abstained=len(abst))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
