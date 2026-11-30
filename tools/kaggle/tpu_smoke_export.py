"""tpu_smoke_export.py PROMPTS RESULTS OUT : the TPU smoke test's training examples (D-208): the smoke run's replies that
passed every production check, with their real prompts, as chat messages -- a miniature of sft.jsonl (D-207)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from nizam.generation.packet import from_record  # noqa: E402
from tools.finetune.grading import grade  # noqa: E402


def main() -> int:
    prompts_dir, results, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    from nizam.generation.render import DatabaseReader
    prompts = {p["request_id"]: p for p in json.loads((prompts_dir / "prompts.json").read_text(encoding="utf-8"))}
    replies = json.loads(results.read_text(encoding="utf-8"))["replies"]
    reader, rows = DatabaseReader(), []
    for r in replies:
        p = prompts.get(r["request_id"])
        if not p or r.get("error"):
            continue
        g = grade(from_record(p["packet"]), r["request_id"], r.get("text") or "", r.get("finish") or "stop", reader)
        if g.verified:
            rows.append(dict(qid=r["request_id"], messages=list(p["messages"]) + [
                {"role": "assistant", "content": r["text"]}]))
    with open(out / "train_examples.jsonl", "w", encoding="utf-8") as f:
        for x in rows:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    print(f"{len(rows)} verified examples -> {out / 'train_examples.jsonl'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
