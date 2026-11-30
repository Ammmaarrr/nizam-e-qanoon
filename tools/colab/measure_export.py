"""measure_export.py OUT : the Colab measurement's examples (D-210), and a cell that writes them inside Colab.

The 8 smoke-run replies that passed every production check (tools/kaggle/tpu_smoke_export.py) are trimmed to the
training sequence by the real trimmer (tools/finetune/trim_examples.trim, distractors and all), so the measured seconds
per step are those of the real run. OUT gets:
  measure_examples.jsonl   {qid, messages}
  measure_cell.py          a Colab cell that writes /content/measure_examples.jsonl (gzip + base64, no Drive needed)
Statute text, invented questions and the model's own verified replies: no judgment text, no user data.
"""
from __future__ import annotations

import base64
import gzip
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from nizam.generation.packet import from_record  # noqa: E402
from tools.finetune.trim_examples import CHARS_PER_TOKEN, trim  # noqa: E402

SMOKE = Path("/mnt/e/nizam-data/embed")


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    prompts = {p["request_id"]: p for p in json.loads((SMOKE / "gensmoke-20261130/prompts.json").read_text("utf-8"))}
    verified = [json.loads(x) for x in open(SMOKE / "tpusmoke-20261130/train_examples.jsonl", encoding="utf-8")]
    rng, rows = random.Random(0), []
    for ex in verified:
        got = trim(from_record(prompts[ex["qid"]]["packet"]), ex["messages"][-1]["content"], ex["qid"], rng,
                   int(8192 * CHARS_PER_TOKEN))
        if got is None:
            print("does not fit:", ex["qid"])
            continue
        _, messages, text = got
        rows.append(dict(qid=ex["qid"], messages=messages + [{"role": "assistant", "content": text}]))
    body = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode("utf-8")
    (out / "measure_examples.jsonl").write_bytes(body)
    blob = base64.b64encode(gzip.compress(body, 9)).decode()
    (out / "measure_cell.py").write_text(
        "# writes /content/measure_examples.jsonl: %d trimmed, verified examples (tools/colab/measure_export.py)\n"
        "import base64, gzip\nB = '%s'\nopen('/content/measure_examples.jsonl', 'wb').write(gzip.decompress("
        "base64.b64decode(B)))\nprint(sum(1 for _ in open('/content/measure_examples.jsonl')), 'examples written')\n"
        % (len(rows), blob), encoding="utf-8")
    print(json.dumps(dict(examples=len(rows), bytes=len(body), cell_chars=len(blob))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
