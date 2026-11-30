"""small_packet_export.py SRC_DIR OUT [--same-as SRC] : the comparison prompts again, assembled under a smaller evidence
budget (D-218).

Saul-7B (Mistral-7B v0.1, a 4,096-token sliding window) wrote noise on every legalcmp4 prompt (11k-27k tokens).
To give it a fair run, each of SRC_DIR/prompts.json's questions goes through the real retrieve() again with the same
scope (as_of, jurisdictions), and assembly admits evidence in its own rank order under NIZAM_EVIDENCE_CHARS (set it
before running; assembly reads it at import). Nothing is chosen by looking at an answer: what is cut is what assembly
ranks lowest. The writer and the legal model then answer the SAME small prompts, so the comparison stays like for like.

With NIZAM_EVIDENCE_CHARS=50000 (the served budget) the run must reproduce SRC_DIR's evidence: --same-as reports how
many packets hold the same items, the proof that re-retrieval matches.
OUT/prompts.json holds [{request_id, question, messages, json_schema, prompt_sha256, packet, prompt_chars}].
Statute text and team-written questions only; no judgment text.
"""
from __future__ import annotations

import json
import os
import statistics
import sys
from dataclasses import replace
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("NIZAM_DENSE_PROFILE", "cpu")
os.environ.setdefault("NIZAM_RERANK_PROFILE", "cpu")

from nizam.generation.contracts import GenerationRequest  # noqa: E402
from nizam.generation.packet import from_grounding, to_record  # noqa: E402
from nizam.generation.prompt import compile_prompt  # noqa: E402
from nizam.generation.providers.openai_compat import inline_refs  # noqa: E402
from nizam.retrieval import gate as G  # noqa: E402
from nizam.storage.lexical import Filters  # noqa: E402


def main() -> int:
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    same_as = Path(sys.argv[sys.argv.index("--same-as") + 1]) if "--same-as" in sys.argv else None
    out.mkdir(parents=True, exist_ok=True)
    rows, abst, same = [], [], 0
    for p in json.loads((src / "prompts.json").read_text(encoding="utf-8")):
        pk = p["packet"]
        f = Filters(as_of=date.fromisoformat(pk["as_of"]), jurisdictions=tuple(pk["jurisdictions"]))
        ctx = G.retrieve(pk["question"], f)
        if not isinstance(ctx, G.GroundingContext):
            abst.append(dict(request_id=p["request_id"], code=getattr(ctx, "code", "?")))
            print(p["request_id"], "ABSTAINED", flush=True)
            continue
        packet = replace(from_grounding(ctx), question=pk["question"])
        pr = compile_prompt(GenerationRequest(request_id=p["request_id"], task="legal_answer", packet=packet))
        chars = sum(len(m["content"]) for m in pr.messages)
        rec = to_record(packet)
        same += [i["key"] for i in rec["items"]] == [i["key"] for i in pk["items"]]
        rows.append(dict(request_id=p["request_id"], question=pk["question"], messages=list(pr.messages),
                         json_schema=inline_refs(pr.json_schema), prompt_sha256=pr.sha256, packet=rec,
                         prompt_chars=chars, items=len(packet.items)))
        print(p["request_id"], len(packet.items), "items", chars, "chars", flush=True)
    (out / "prompts.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    (out / "abstained.json").write_text(json.dumps(abst, ensure_ascii=False, indent=1), encoding="utf-8")
    ch = [r["prompt_chars"] for r in rows]
    print(json.dumps(dict(budget=os.environ.get("NIZAM_EVIDENCE_CHARS", "50000"), prompts=len(rows),
                          abstained=len(abst), prompt_chars_median=statistics.median(ch) if ch else None,
                          prompt_chars_max=max(ch) if ch else None,
                          same_items_as_source=same if same_as else None)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
