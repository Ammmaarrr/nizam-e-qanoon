"""full_export.py OUT DIR [DIR ...] [--session-s 36000] : the full candidate run, in session-sized chunks (D-233).

FINETUNE-PLAN §3.4; D-227 (every packet, after the prompt is final). For each DIR (finetune/v1, finetune/v3, ...):
  - every prompt is compiled AGAIN from its stored packet by today's compiler, so the whole run is on one policy
    (the one in code at export; the manifest names it). Packets are not re-retrieved: they are the evidence that
    passed the gate when the question was built;
  - a prompt whose seed law is held out (trim_examples.held_out) is not generated: it goes to OUT/heldout.jsonl with
    its production prompt, to choose the checkpoint and measure tuned against base;
  - each prompt carries k, its candidate count, from its difficulty tier (difficulty.py: easy 1, medium 2, hard 4):
    more tries where a clean reply is rarer, so the selected set does not drift toward easy prompts;
  - prompts are packed into chunks whose estimated time fits one Kaggle session (12 h; --session-s leaves room for
    the build and the model download). Estimate: 120 s for a prompt's first reply (pilot3 uncached median 117 s),
    70 s for each further one (its prompt is cached: 69 s).
OUT/chunk-NN/{prompts.jsonl, config.json} are private Kaggle datasets for gen_smoke_kernel.py, one per session; OUT/
manifest.json has the policy, counts by tier and source, the chunks and their estimated hours.
"""
from __future__ import annotations

import argparse
import collections
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from nizam.generation.contracts import GenerationRequest  # noqa: E402
from nizam.generation.packet import from_record  # noqa: E402
from nizam.generation.prompt import POLICY_VERSION, compile_prompt  # noqa: E402
from nizam.generation.providers.openai_compat import inline_refs  # noqa: E402
from tools.finetune.difficulty import CANDIDATES, WEIGHTS, features, tier  # noqa: E402
from tools.finetune.trim_examples import held_out  # noqa: E402

FIRST_S, MORE_S = 120, 70


def seed_law(row: dict, q: dict) -> str | None:
    if q.get("law"):
        return q["law"]
    it = next((i for i in row["packet"]["items"] if i["key"] == q.get("seed_provision")), None)
    return dict(it.get("facts") or []).get("instrument_id") if it else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("dirs", type=Path, nargs="+")
    ap.add_argument("--session-s", type=float, default=36000)
    ap.add_argument("--temperature", type=float, default=0.7)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    rows, held, stats = [], [], collections.Counter()
    with open(a.out / "heldout.jsonl", "w", encoding="utf-8") as hf:
        for d in a.dirs:
            qs = {json.loads(x)["qid"]: json.loads(x) for x in open(d / "questions.jsonl", encoding="utf-8")}
            for x in open(d / "prompts.jsonl", encoding="utf-8"):
                r = json.loads(x)
                q = qs.get(r["qid"], {})
                pr = compile_prompt(GenerationRequest(request_id=r["qid"], task="legal_answer",
                                                      packet=from_record(r["packet"])))
                f = features(r, q.get("form"), q.get("seed_provision"), q.get("family"))
                t = tier(sum(WEIGHTS[k] for k, v in f.items() if v))
                row = dict(qid=r["qid"], request_id=r["qid"], messages=list(pr.messages),
                           json_schema=inline_refs(pr.json_schema), k=CANDIDATES[t])
                if held_out(seed_law(r, q)):
                    hf.write(json.dumps(dict(row, tier=t, source=d.name), ensure_ascii=False) + "\n")
                    stats[f"heldout:{t}"] += 1
                    continue
                rows.append((row, t, d.name))
                stats[f"{d.name}:{t}"] += 1
    # hard prompts first in every chunk's order is not needed; spread tiers evenly across chunks instead, so each
    # session's yield is typical and an early stop loses no stratum
    rows.sort(key=lambda x: (x[0]["qid"]))
    chunks, cur, cur_s = [], [], 0.0
    for row, t, src in rows:
        est = FIRST_S + MORE_S * (row["k"] - 1)
        if cur and cur_s + est > a.session_s:
            chunks.append((cur, cur_s))
            cur, cur_s = [], 0.0
        cur.append(row)
        cur_s += est
    if cur:
        chunks.append((cur, cur_s))
    for n, (rs, est) in enumerate(chunks):
        c = a.out / f"chunk-{n:02d}"
        c.mkdir(exist_ok=True)
        with open(c / "prompts.jsonl", "w", encoding="utf-8") as f:
            for r in rs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        (c / "config.json").write_text(json.dumps(dict(k=1, temperature=a.temperature, time_budget_s=a.session_s)))
    rev = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    total_s = sum(e for _, e in chunks)
    manifest = dict(policy=POLICY_VERSION, revision=rev, prompts=len(rows), heldout=sum(1 for _ in open(a.out / "heldout.jsonl")),
                    candidates=sum(r["k"] for r, _, _ in rows), by=dict(sorted(stats.items())),
                    chunks=[dict(name=f"chunk-{n:02d}", prompts=len(rs), est_hours=round(e / 3600, 1))
                            for n, (rs, e) in enumerate(chunks)],
                    est_session_hours=round(total_s / 3600, 1))
    (a.out / "manifest.json").write_text(json.dumps(manifest, indent=1))
    print(json.dumps({k: v for k, v in manifest.items() if k != "chunks"}), f"chunks={len(chunks)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
