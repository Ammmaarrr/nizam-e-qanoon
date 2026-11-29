"""gen_smoke_grade.py INPUTS RESULTS : grade the smoke kernel's replies through the real pipeline (D-203).

INPUTS is gen_smoke_export.py's directory (prompts.json, with each packet); RESULTS the kernel's out/results.json. For
each reply: the packet is rebuilt from its record and the prompt recompiled (its sha256 must equal the exported one,
so the reply answers exactly that prompt); the reply goes through propose() as the provider's completion (T0: JSON,
schema, handles, words, quotes located), then the renderer against the live database, T1, and T4's register and
whole-answer gate. Prints one line per reply and a summary; writes RESULTS' directory /graded.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from nizam.generation import t1, t4  # noqa: E402
from nizam.generation.contracts import Draft, GenerationRequest, ProviderCompletion  # noqa: E402
from nizam.generation.draft import propose  # noqa: E402
from nizam.generation.packet import from_record  # noqa: E402
from nizam.generation.prompt import compile_prompt  # noqa: E402
from nizam.generation.providers.fake import ScriptedProvider  # noqa: E402
from nizam.generation.render import DatabaseReader, render  # noqa: E402


REGRADE = "--regrade" in sys.argv   # today's checks on replies written under an earlier prompt (the replies' T0 is
                                    # unchanged by a policy edit; the grade says it was a regrade)


def main() -> int:
    inputs, results = Path(sys.argv[1]), Path(sys.argv[2])
    prompts = {p["request_id"]: p for p in json.loads((inputs / "prompts.json").read_text(encoding="utf-8"))}
    res = json.loads(results.read_text(encoding="utf-8"))
    graded = []
    for r in res.get("replies", []):
        p = prompts[r["request_id"]]
        packet = from_record(p["packet"])
        req = GenerationRequest(request_id=r["request_id"], task="legal_answer", packet=packet)
        row = dict(request_id=r["request_id"], question=p["question"], seconds=r.get("seconds"),
                   usage=r.get("usage"), finish=r.get("finish"))
        if compile_prompt(req).sha256 != p["prompt_sha256"] and not REGRADE:
            row["outcome"] = "PROMPT_CHANGED_SINCE_EXPORT"
            graded.append(row)
            continue
        if r.get("error"):
            row["outcome"] = f"KERNEL_ERROR {r['error'][:120]}"
            graded.append(row)
            continue
        out = propose(req, ScriptedProvider(ProviderCompletion(text=r.get("text") or "",
                                                               finish=r.get("finish") or "stop", model="smoke")))
        if not isinstance(out, Draft):
            row.update(outcome=f"T0 {out.code}", detail=out.detail[:300])
            graded.append(row)
            continue
        rendered = t4.register(t1.apply(render(out, packet, DatabaseReader()), packet))
        final = t4.gate(rendered, packet)
        quotes = [s for b in out.blocks for c in b.claims for s in c.support if s.quote]
        row.update(outcome="VERIFIED" if isinstance(final, t4.VerifiedAnswer) else final.code,
                   claims=len(rendered.claims), rendered=sum(c.status == "rendered" for c in rendered.claims),
                   quotes=len(quotes), missing_facts=len(out.missing_facts),
                   rejected=[(c.claim_id, c.reason[:90]) for c in rendered.claims if c.status != "rendered"],
                   incomplete=list(getattr(final, "reasons", ()))[:3],
                   blocks=[b.kind for b in out.blocks],
                   claims_text=[(c.claim_id, c.text) for b in out.blocks for c in b.claims])
        graded.append(row)
    for g in graded:
        print(f"{g['request_id']} {g.get('seconds')}s {g['outcome']:38} claims {g.get('rendered', '-')}/"
              f"{g.get('claims', '-')} quotes {g.get('quotes', '-')} | {g['question'][:60]}")
        for cid, why in g.get("rejected", []):
            print("      rejected", cid, why)
        for why in g.get("incomplete", []):
            print("      incomplete:", why[:110])
    ok = sum(g["outcome"] == "VERIFIED" for g in graded)
    t0 = sum(str(g["outcome"]).startswith("T0") for g in graded)
    print(f"\nverified {ok} of {len(graded)}; refused at T0 {t0}; "
          f"claims rendered {sum(g.get('rendered', 0) for g in graded)} of {sum(g.get('claims', 0) for g in graded)}")
    (results.parent / "graded.json").write_text(json.dumps(graded, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
