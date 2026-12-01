"""review_sheet.py : the people steps' sheets (FINETUNE-PLAN §3.6; D-235). CSV, UTF-8 with a byte-order mark so Excel
opens Urdu correctly; one row per thing to judge, blank columns for the reviewer.

  review_sheet.py lawyer DIR OUT.csv [--n 50] [--seed 0]
      examples from DIR/sft.jsonl (the replies that would be trained), half of them high-risk (a claim tagged liberty,
      deadline, custody or eviction), the rest at random. One row per claim: the question, the claim, its citation AS
      THE DATABASE RENDERS IT (never the model's words, INV-1), the exact quoted words, and the provision's words.
      The reviewer fills `faithful` (Y / N / PARTLY) and `problem`. Acceptance: >= 97% of claims faithful.
  review_sheet.py urdu REWRITE_DIR RESULTS_JSON OUT.csv [--n 60] [--seed 0]
      rewrites (rewrite_export seeds, the kernel's results.json) that pass rewrite_import.check, spread over places.
      One row per question: the English situation, its Urdu and Roman Urdu. The reviewer fills `urdu_ok`,
      `roman_ok` (Y / N) and `correction` (wrong words, a wrong name, an unnatural phrase).
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

HIGH_RISK = {"liberty", "deadline", "custody", "eviction"}


def lawyer(a) -> int:
    from nizam.generation.contracts import Draft, GenerationRequest, ProviderCompletion
    from nizam.generation.draft import propose
    from nizam.generation.packet import from_record
    from nizam.generation.providers.fake import ScriptedProvider
    from nizam.generation.render import DatabaseReader, render
    prompts = {json.loads(x)["qid"]: json.loads(x) for x in open(a.dir / "prompts.jsonl", encoding="utf-8")}
    sft = [json.loads(x) for x in open(a.dir / "sft.jsonl", encoding="utf-8")]
    risky = [r for r in sft if HIGH_RISK & set(t for b in json.loads(r["messages"][-1]["content"]).get("blocks", [])
                                               for c in b.get("claims", []) for t in c.get("risk_tags", []))]
    rng = random.Random(a.seed)
    pick = rng.sample(risky, min(len(risky), a.n // 2))
    rest = [r for r in sft if r not in pick]
    pick += rng.sample(rest, min(len(rest), a.n - len(pick)))
    reader, rows = DatabaseReader(), []
    for ex in pick:
        p = prompts[ex["qid"]]
        packet = from_record(p["packet"])
        text = ex["messages"][-1]["content"]
        out = propose(GenerationRequest(request_id=ex["qid"], task="legal_answer", packet=packet),
                      ScriptedProvider(ProviderCompletion(text=text, finish="stop", model="sft")))
        if not isinstance(out, Draft):
            continue
        rd = render(out, packet, reader)
        for c in rd.claims:
            cites = [rd.citations[h] for h in c.citations if h in rd.citations]
            rows.append(dict(example=ex["qid"], question=p["question"], block=c.block_kind, claim_id=c.claim_id,
                             claim=c.text, citation="; ".join(x.label for x in cites),
                             quoted_words=" | ".join(q.text for q in c.quotes),
                             provision_words=" || ".join(packet.item(h).text[:1500] for h in c.citations),
                             faithful="", problem=""))
    _write(a.out, rows)
    print(json.dumps(dict(examples=len(pick), high_risk=min(len(risky), a.n // 2), claims=len(rows), out=str(a.out))))
    return 0


def urdu(a) -> int:
    from tools.finetune.rewrite_import import check
    seeds = {json.loads(x)["request_id"]: json.loads(x) for x in open(a.rewrite_dir / "seeds.jsonl", encoding="utf-8")}
    ok = collections.defaultdict(list)
    for r in json.loads(a.results.read_text(encoding="utf-8")).get("replies", []):
        try:
            d = json.loads(r.get("text") or "")
        except ValueError:
            continue
        if r["request_id"] in seeds and not check(d):
            ok[seeds[r["request_id"]]["place"]].append((r["request_id"], d))
    rng = random.Random(a.seed)
    for v in ok.values():
        rng.shuffle(v)
    pick = []
    while len(pick) < a.n and any(ok.values()):        # round-robin over places, so every place is read
        for place in sorted(ok):
            if ok[place] and len(pick) < a.n:
                pick.append((place, *ok[place].pop()))
    rows = [dict(id=rid, place=place, english=d["situation_en"], urdu=d["urdu"], roman_urdu=d["roman_urdu"],
                 urdu_ok="", roman_ok="", correction="") for place, rid, d in pick]
    _write(a.out, rows)
    print(json.dumps(dict(questions=len(rows), places=collections.Counter(r["place"] for r in rows), out=str(a.out))))
    return 0


def _write(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["empty"])
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="mode", required=True)
    lw = sub.add_parser("lawyer")
    lw.add_argument("dir", type=Path)
    lw.add_argument("out", type=Path)
    lw.add_argument("--n", type=int, default=50)
    lw.add_argument("--seed", type=int, default=0)
    ur = sub.add_parser("urdu")
    ur.add_argument("rewrite_dir", type=Path)
    ur.add_argument("results", type=Path)
    ur.add_argument("out", type=Path)
    ur.add_argument("--n", type=int, default=60)
    ur.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    return lawyer(a) if a.mode == "lawyer" else urdu(a)


if __name__ == "__main__":
    raise SystemExit(main())
