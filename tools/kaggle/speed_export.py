"""speed_export.py OUT [np4] : the speed test's inputs (D-252) for tools/kaggle/speed_kernel.py.

With np4 (D-258): 100 prompts drawn (seed 258) from what will be generated (the five sets after full_export.cap_hard at
3,000), none of the first test's 16; one greedy reply each for today's setup and for four at once, then both again on
the first 24 prompts with two replies each (as generation runs). The rule is evals/results/np4-rule-2026-12-03.json.

prompts.jsonl: 16 real training prompts exactly as built (messages and inlined json_schema untouched; nothing trimmed),
8 from hard1-import (hard families) and 8 from v3gpu (situations), drawn with a fixed seed; the packet record is left
out because the request does not send it. config.json: the configurations, baseline first, each lossless by design.
"""
import json
import random
import sys
from pathlib import Path

F = Path("/mnt/e/nizam-data/finetune")
out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
rng = random.Random(252)
rows = []
for d, n in (("hard1-import", 8), ("v3gpu", 8)):
    pool = [json.loads(x) for x in open(F / d / "prompts.jsonl", encoding="utf-8")]
    for r in rng.sample(pool, n):
        rows.append(dict(request_id=f"{d}:{r['qid']}", messages=r["messages"], json_schema=r["json_schema"]))
with open(out / "prompts.jsonl", "w", encoding="utf-8") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
L = "-sm layer"
if len(sys.argv) > 2 and sys.argv[2] == "np4":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from tools.finetune.full_export import cap_hard
    items, prompts = [], {}
    for d in ("v1gpu", "lw1gpu", "v3gpu", "v3gpu2", "hard1-import"):
        q = {x["qid"]: x for x in map(json.loads, open(F / d / "questions.jsonl", encoding="utf-8"))}
        for x in map(json.loads, open(F / d / "difficulty.jsonl", encoding="utf-8")):
            s = q.get(x["qid"], {})
            items.append(dict(rid=f"{d}:{x['qid']}", tier=x["tier"], stratum=s.get("family") or d.removesuffix("gpu2")
                              .removesuffix("gpu"), group=f"{d}:{s.get('seed_request') or x['qid']}"))
        prompts |= {f"{d}:{r['qid']}": r for r in map(json.loads, open(F / d / "prompts.jsonl", encoding="utf-8"))}
    first = {r["request_id"] for r in rows}
    pool = sorted(i["rid"] for i in cap_hard(items, 3000)[0] if i["rid"] not in first)
    picked = random.Random(258).sample(pool, 100)
    tier = {i["rid"]: i["tier"] for i in items}
    with open(out / "prompts.jsonl", "w", encoding="utf-8") as f:
        for rid in picked:
            r = prompts[rid]
            f.write(json.dumps(dict(request_id=rid, messages=r["messages"], json_schema=r["json_schema"]),
                               ensure_ascii=False) + "\n")
    configs = [dict(name="base", build="fixed", flags=L), dict(name="np4", build="fixed", flags=L, parallel=4),
               dict(name="base_k2", build="fixed", flags=L, n=24, k=2),
               dict(name="np4_k2", build="fixed", flags=L, n=24, k=2, parallel=4)]
    # the commit base_master ran on: its 16 greedy replies were byte for byte those of today's build (D-254)
    json.dump(dict(configs=configs, budget_s=18000, builds=dict(fixed="ee4671584cbb7da8a281e7ee846c61083fb63f58")),
              open(out / "config.json", "w"), indent=1)
    import collections
    print(json.dumps(dict(prompts=len(picked), pool=len(pool), tiers=collections.Counter(tier[r] for r in picked),
                          sets=collections.Counter(r.split(":")[0] for r in picked))))
    raise SystemExit(0)
configs = [
    dict(name="base_pinned", build="pinned", flags=L),                  # today's generation, the reference replies
    dict(name="base_master", build="master", flags=L),                  # the newer build alone
    dict(name="ubatch2048", build="master", flags=L + " -b 2048 -ub 2048"),     # prefill in bigger steps
    dict(name="row", build="master", flags="-sm row"),                  # both cards on every layer
    dict(name="tensor", build="master", flags="-sm tensor"),            # both cards, weights and cache (experimental)
    dict(name="np4", build="master", flags=L, parallel=4),              # four answers per weight read
    dict(name="ngram_simple", build="master", flags=L + " --spec-type ngram-simple --spec-draft-n-max 64"),
    dict(name="ngram_mod", build="master", flags=L + " --spec-type ngram-mod"),
    dict(name="mtp", build="master", flags=L + " --spec-type draft-mtp"),
    dict(name="np4_ngram", build="master", flags=L + " --spec-type ngram-simple --spec-draft-n-max 64", parallel=4),
]
json.dump(dict(configs=configs, budget_s=2100), open(out / "config.json", "w"), indent=1)
print(json.dumps(dict(prompts=len(rows), configs=[c["name"] for c in configs], out=str(out))))
