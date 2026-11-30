"""compare_export.py OUT [--n 30] : the prompts every writer in a comparison answers (D-213).

The 9 smoke questions (policy /4, legalcmp-20261130) plus N built training packets (<CORPUS_ROOT>/finetune/v1),
taken round-robin over the question forms by tools/kaggle/pilot_export.sample. OUT/prompts.json holds
[{request_id, question, messages, json_schema, prompt_sha256, packet}], the shape gen_smoke_kernel.py reads and
model_compare_grade.py grades. Statute text and generated questions only: no judgment text, no user data.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.kaggle.pilot_export import sample  # noqa: E402

DATA = Path("/mnt/e/nizam-data")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--n", type=int, default=30)
    a = ap.parse_args()
    smoke = json.loads((DATA / "embed/legalcmp-20261130/prompts.json").read_text(encoding="utf-8"))
    v1 = DATA / "finetune/v1"
    prompts = [json.loads(x) for x in open(v1 / "prompts.jsonl", encoding="utf-8")]
    forms = {json.loads(x)["qid"]: json.loads(x)["form"] for x in open(v1 / "questions.jsonl", encoding="utf-8")}
    picked = sample(prompts, forms, {}, a.n)
    rows = smoke + [dict(request_id=p["qid"], question=p["question"], messages=p["messages"],
                         json_schema=p["json_schema"], prompt_sha256=p["prompt_sha256"], packet=p["packet"])
                    for p in picked]
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "prompts.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(dict(prompts=len(rows), smoke=len(smoke), training_style=len(picked),
                          forms={f: sum(forms.get(p["qid"]) == f for p in picked) for f in set(forms.values())})))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
