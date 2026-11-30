"""pilot_export.py DIR OUT [--n 200] [--k 2] [--temperature 0.7] [--budget-s 37800] : the fine-tuning pilot's inputs.

FINETUNE-PLAN §7 decision point 2 (D-209): N built prompts from DIR/prompts.jsonl, taken round-robin over the question
forms (citizen, professional, open, lookup, punishment) in qid order, so every form is in the pilot. A prompt whose seed
law is held out (tools/finetune/trim_examples.held_out) is never sampled: held-out laws are never trained on.
OUT holds, for a private Kaggle dataset read by tools/kaggle/gen_smoke_kernel.py:
  prompts.jsonl  {qid, request_id, messages, json_schema}: exactly what the production adapter sends
  config.json    {k, temperature, time_budget_s}: K replies a prompt, the first at temperature 0
  manifest.json  {revision, policy, count, forms, built}
Statute text and generated questions only: no judgment text, no user data. The packets stay on the laptop; the
candidates come back and are graded there (tools/finetune/select_examples.py).
"""
from __future__ import annotations

import argparse
import collections
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.finetune.trim_examples import held_out  # noqa: E402


def sample(prompts: list[dict], form_of: dict, law_of: dict, n: int) -> list[dict]:
    groups = collections.OrderedDict()
    for p in sorted(prompts, key=lambda p: p["qid"]):
        if held_out(law_of.get(p["qid"])):
            continue
        groups.setdefault(form_of.get(p["qid"], "?"), []).append(p)
    out, queues = [], [list(g) for g in groups.values()]
    while len(out) < n and any(queues):
        for q in queues:
            if q and len(out) < n:
                out.append(q.pop(0))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dir", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--k", type=int, default=2)
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--budget-s", type=float, default=37800)     # 10.5 h of a 12 h session, after build and fetch
    a = ap.parse_args()
    from nizam.storage.db import connect
    prompts = [json.loads(x) for x in open(a.dir / "prompts.jsonl", encoding="utf-8")]
    qs = {json.loads(x)["qid"]: json.loads(x) for x in open(a.dir / "questions.jsonl", encoding="utf-8")}
    with connect() as c, c.cursor() as cur:
        cur.execute("SELECT id::text, instrument_id::text FROM provision WHERE id = ANY(%s::uuid[])",
                    ([q["seed_provision"] for q in qs.values()],))
        inst = dict(cur.fetchall())
    law_of = {qid: inst.get(q["seed_provision"]) for qid, q in qs.items()}
    picked = sample(prompts, {qid: q["form"] for qid, q in qs.items()}, law_of, a.n)
    a.out.mkdir(parents=True, exist_ok=True)
    with open(a.out / "prompts.jsonl", "w", encoding="utf-8") as f:
        for p in picked:
            f.write(json.dumps({k: p[k] for k in ("qid", "request_id", "messages", "json_schema")},
                               ensure_ascii=False) + "\n")
    (a.out / "config.json").write_text(json.dumps(dict(k=a.k, temperature=a.temperature, time_budget_s=a.budget_s)))
    rev = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    forms = collections.Counter(qs[p["qid"]]["form"] for p in picked)
    manifest = dict(revision=rev, policy=picked[0]["policy"] if picked else None, count=len(picked),
                    forms=dict(forms), built=date.today().isoformat())
    (a.out / "manifest.json").write_text(json.dumps(manifest, indent=1))
    print(json.dumps(manifest))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
