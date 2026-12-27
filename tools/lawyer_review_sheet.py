"""D-424: a printable sheet on which an advocate marks our answers right or wrong.

    python tools/lawyer_review_sheet.py ANSWERS_DIR OUT.html

ANSWERS_DIR holds one JSON per question: {"question": {"q", "territory"}, "answer": <the API's answer>}. Each answer is
printed as the reader sees it, with every citation and the law's own quoted words beside it, then the marks the
annotation needs: is each statement right, is the law named the right one and still in force, what is missing. The
sheet holds users' or golden questions, so OUT is refused inside the repository (it is public)."""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLACES = {"punjab": "Punjab", "sindh": "Sindh", "kp": "Khyber Pakhtunkhwa", "balochistan": "Balochistan",
          "ict": "Islamabad", "ajk": "Azad Jammu and Kashmir", "gb": "Gilgit-Baltistan"}
CSS = """body{font:15px/1.5 Georgia,serif;max-width:820px;margin:24px auto;padding:0 16px;color:#1a1f1c}
h1{font-size:24px}h2{font-size:19px;margin:0 0 4px}h3{font-size:15px;margin:14px 0 4px}
section{border-top:2px solid #17352e;padding:16px 0;page-break-before:always}section:first-of-type{page-break-before:auto}
.c{color:#5a625c;font-size:13px}.q{border-left:3px solid #b8873c;padding-left:10px;margin:6px 0;font-size:14px}
table{border-collapse:collapse;width:100%;margin-top:14px}td{border:1px solid #8e958e;padding:6px;vertical-align:top}
.n{height:60px}ul{margin:4px 0 4px 20px;padding:0}"""
ASK = ("Is the short answer right?", "Is every statement below it right?", "Is each law named the right law for this place?",
       "Is each law still in force?", "Is any condition, exception or time limit missing?")


def sheet(rows: list[dict]) -> str:
    e = html.escape
    out = [f"<!doctype html><meta charset=utf-8><title>Answers for review by an advocate</title><style>{CSS}</style>",
           "<h1>Answers for review by an advocate</h1><p>Reviewer: ____________________ &nbsp; Date: ____________</p>",
           "<p>Each page is one question and the answer the app gave. Please mark it as you would a junior's note. "
           "A short correction is enough; a section number helps us most.</p>"]
    for n, r in enumerate(rows, 1):
        a, cit = r["answer"], r["answer"].get("citations") or {}

        def names(hs) -> str:
            seen = dict.fromkeys((cit.get(h) or {}).get("label") or h for h in hs or [])
            return f' <span class=c>[{e("; ".join(seen))}]</span>' if seen else ""

        def lines(xs) -> str:
            return "<ul>" + "".join(f"<li>{e(x['text'])}{names(x.get('citations'))}</li>" for x in xs) + "</ul>"
        q = r["question"]
        out.append(f"<section><h2>{n}. {e(q['q'])}</h2><p class=c>Place: "
                   f"{e(PLACES.get(q.get('territory'), 'not chosen'))}</p>")
        rep = a.get("reply") or {}
        if a.get("outcome") != "answer":
            out.append(f"<p>No answer was given ({e(str(a.get('note') or a.get('outcome')))}). Should there be one?</p>")
        for x in rep.get("short") or []:
            out.append(f"<p><b>{e(x['text'])}</b>{names(x.get('citations'))}</p>")
        for s in rep.get("sections") or []:
            out.append(f"<h3>{e(s['heading'])}</h3>{lines(s['lines'])}")
        for x in rep.get("lists") or []:
            out.append(f"<h3>The law's own list{names([x['citation']])}</h3><p>{e(x['opener'])}</p><ul>" + "".join(
                f"<li style='margin-left:{18 * i['depth']}px'>{e(i['label'])} {e(i['text'])}</li>" for i in x["items"])
                + "</ul>" + "".join(f"<p>{e(t)}</p>" for t in x.get("tail") or []))
        for key, head in (("times", "Time limits the law sets"), ("next_steps", "What the law allows next"), ("changes_if", "What would change this"),
                          ("procedure", "How an application is heard"), ("applies", "What this law applies to"),
                          ("limits", "Limits the law sets")):
            if rep.get(key):
                out.append(f"<h3>{head}</h3>{lines(rep[key])}")
        for x in rep.get("other_laws") or []:
            out.append(f"<h3>Another law on this subject{names([x['citation']])}</h3>{lines(x['applies'])}")
        if rep.get("not_found"):
            out.append("<h3>Said not to be found</h3><ul>" + "".join(f"<li>{e(str(x))}</li>" for x in rep["not_found"])
                       + "</ul>")
        quotes = dict.fromkeys((x["handle"], x["text"]) for b in a.get("blocks") or [] for c in b["claims"]
                               for x in c.get("quotes") or [])
        if quotes:
            out.append("<h3>The law's words it rests on</h3>" + "".join(
                f"<div class=q>{e(t)}{names([h])}</div>" for h, t in quotes))
        out.append("<table>" + "".join(f"<tr><td>{x}</td><td width=170>Yes &nbsp; No &nbsp; Not sure</td></tr>"
                                       for x in ASK)
                   + "<tr><td colspan=2 class=n>What is wrong or missing, with the section:</td></tr></table></section>")
    return "\n".join(out)


if __name__ == "__main__":
    src, dst = Path(sys.argv[1]), Path(sys.argv[2]).resolve()
    if ROOT in dst.parents:
        sys.exit("refused: the sheet holds questions and answers, and this repository is public")
    got = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(src.glob("*.json"))]
    dst.write_text(sheet(got), encoding="utf-8")
    print(len(got), "answers ->", dst)
