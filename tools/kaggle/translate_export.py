"""translate_export.py OUT : the translation comparison's inputs (D-213): the dev split's Urdu-stratum golden questions
(Arabic script and Roman Urdu) that expect an answer, as questions.json [{id, text, script}], plus models.json.
Only the question text leaves the laptop; each case's English intended meaning and gold stay here
(evals/translation_eval.py)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evals"))

from lexical_benchmark import cases  # noqa: E402

MODELS = ["hy-mt3-7b", "madlad400-7b", "gemmax2-9b", "gemma-4-e4b"]


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    qs = [dict(id=d["caseId"], text=d["question"]["text"], script=d["question"].get("script"))
          for d, _ in cases("dev") if d["stratum"] == "urdu"]
    (out / "questions.json").write_text(json.dumps(qs, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "models.json").write_text(json.dumps(MODELS))
    print(len(qs), "questions;", sum(q["script"] == "arabic" for q in qs), "Urdu script")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
