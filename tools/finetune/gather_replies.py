"""gather_replies.py OUT EXPORT SETS CHUNK [CHUNK ...] : one directory select_examples.py can grade, from chunks of a full run.

SETS is the directory holding the source sets the export was built from (full1: finetune/fresh, the D-259 pass), not
an older copy of them: a packet from another copy may differ from the one the prompt was compiled from.

The full run (full_export.py, D-259/D-261) writes EXPORT/chunk-NN/prompts.jsonl (the prompt as compiled at export, no
packet) and the chain fetches EXPORT/replies/chunk-NN.jsonl (the candidates). The packet and the question live in the
source set the prompt came from: the sets EXPORT/manifest.json counts ("v1gpu:easy" -> SETS/v1gpu). A qid found in
two sets is refused, since its packet would be ambiguous.

OUT gets prompts.jsonl (the chunk's messages, so an example pairs a reply with the very prompt that produced it, and the
source's packet), questions.jsonl, difficulty.jsonl (where the source has one) and candidates.jsonl. A prompt whose
source packet is missing is refused, not skipped: an ungraded prompt would vanish from the counts.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def rows(p: Path) -> list[dict]:
    return [json.loads(x) for x in open(p, encoding="utf-8")] if p.exists() else []


def gather(out: Path, export: Path, sets: Path, chunks: list[str]) -> dict:
    prompts = [r for c in chunks for r in rows(export / f"chunk-{c}" / "prompts.jsonl")]
    cands = [r for c in chunks for r in rows(export / "replies" / f"chunk-{c}.jsonl")]
    missing_replies = [c for c in chunks if not (export / "replies" / f"chunk-{c}.jsonl").exists()]
    if missing_replies:
        raise SystemExit(f"no replies fetched for chunk(s) {missing_replies}")
    by = json.loads((export / "manifest.json").read_text(encoding="utf-8"))["by"]
    sources = sorted({k.split(":", 1)[0] for k in by} - {"garbled", "heldout", "over-cap"})
    packets, questions, tiers, seen = {}, {}, {}, {}
    for s in sources:
        d = sets / s
        if not (d / "prompts.jsonl").exists():
            raise SystemExit(f"{d}/prompts.jsonl missing: is {sets} the directory the export was built from?")
        for r in rows(d / "prompts.jsonl"):
            if r["qid"] in seen and seen[r["qid"]] != s:
                raise SystemExit(f"qid {r['qid']} is in both {seen[r['qid']]} and {s}")
            seen[r["qid"]], packets[r["qid"]] = s, r["packet"]
        questions.update({r["qid"]: r for r in rows(d / "questions.jsonl")})
        tiers.update({r["qid"]: r for r in rows(d / "difficulty.jsonl")})
    lost = [r["qid"] for r in prompts if r["qid"] not in packets]
    if lost:
        raise SystemExit(f"{len(lost)} prompts have no packet in their source set, e.g. {lost[:5]}")
    asked = {r["qid"] for r in prompts}
    stray = sorted({c["qid"] for c in cands} - asked)
    if stray:
        raise SystemExit(f"{len(stray)} candidates answer a prompt not in these chunks, e.g. {stray[:5]}")
    out.mkdir(parents=True, exist_ok=True)

    def write(name, rs):
        with open(out / name, "w", encoding="utf-8") as f:
            for r in rs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    write("prompts.jsonl", [dict(qid=r["qid"], request_id=r["request_id"], messages=r["messages"],
                                 packet=packets[r["qid"]]) for r in prompts])
    write("questions.jsonl", [questions.get(r["qid"], dict(qid=r["qid"], form=None)) for r in prompts])
    write("difficulty.jsonl", [tiers[q] for q in asked if q in tiers])
    write("candidates.jsonl", cands)
    used = sorted({seen[q] for q in asked})
    return dict(chunks=chunks, prompts=len(prompts), candidates=len(cands), sources=used,
                prompts_without_reply=len(asked - {c["qid"] for c in cands}))


if __name__ == "__main__":
    if len(sys.argv) < 5:
        raise SystemExit(__doc__)
    print(json.dumps(gather(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4:]), indent=1))
