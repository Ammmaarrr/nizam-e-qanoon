"""D-423: the reply's first word on yes/no questions, two field orders side by side (the label before or after the
sentence it names). Live only. RUN_DIR OUT.json [--workers 4]; the golden dev questions only."""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import reply_eval as E
from nizam.generation import reply as R


def variant(name: str):
    base = R.schema

    def schema(*a, **k):
        s = base(*a, **k)
        first = ("short_answer", "answer_type") if name == "text_first" else ("answer_type", "short_answer")
        p = s["properties"]
        s["properties"] = {k2: p[k2] for k2 in first + ("sections", "next_steps", "changes_if", "question_back")}
        s["required"] = list(s["properties"])
        return s
    return base, schema


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("run", type=Path)
    a.add_argument("out", type=Path)
    a.add_argument("--workers", type=int, default=4)
    a = a.parse_args()
    from nizam.api.answers import writer
    provider = writer(base=True)
    rows = [x for x in E.verified(a.run, None) if "yes" in R.answer_types(x[1].question) and
            "?" in (x[1].question or "").replace("\u061f", "?")]
    out = {}
    for name in ("label_first", "text_first"):
        base, R.schema = variant(name)
        with ThreadPoolExecutor(a.workers) as ex:
            reps = list(ex.map(lambda x: R.compose(x[2], x[1], provider), rows))
        R.schema = base
        out[name] = [dict(id=x[0], q=x[1].question, type=r.answer_type, failure=r.failure,
                          short=[t.text for t in r.short], raw=r.completion.text if r.completion else None)
                     for x, r in zip(rows, reps)]
        a.out.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print(name, len(reps), "failures", sum(1 for r in reps if r.failure), flush=True)


if __name__ == "__main__":
    main()
