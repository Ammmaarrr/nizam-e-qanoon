"""speed_export.py OUT : the speed test's inputs (D-252) for tools/kaggle/speed_kernel.py.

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
