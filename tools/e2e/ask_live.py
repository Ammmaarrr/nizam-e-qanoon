"""D-423: ask the live API a set of questions and check every reply against the owner's review (26 Dec 2026, §9).

    python tools/e2e/ask_live.py API_BASE QUESTIONS.json OUT_DIR [--workers 2]

QUESTIONS.json: [{"id", "q", "territory"?, "language"?, "reading_level"?, "must_cite"?: [law words], "must_not_cite"?: [law words],
"expect"?: "answer" | "abstained" | "any"}]. Each reply is saved whole as OUT_DIR/<id>.json; summary.json holds, per
question, the outcome, the times, the laws cited and every check that failed. The question file stays outside the
repository (the repository is public).

Automatic failures (review §9), on what the reader is shown:
  REPEALED_SHOWN   a cited law the record says is not current, cited by a reply line or a claim
  NO_SHORT         an answer with no short answer
  DUPLICATE        two lines with the same words
  CITED_NOT_FOUND  a citation on a "not found" line
  ASKS_PLACE       a question back about the place the scope gives
  HTTP_ERROR       the service refused the request or failed
  NO_ANSWER        the writer's reply did not pass the checks, so the reader got nothing
  MACHINE_WORDS    "the evidence provided", "in accordance with the provisions of that section", and the like
plus the question's own expectations (must_cite, must_not_cite, expect).
"""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

_MACHINE = re.compile(r"the evidence (?:provided|given)|in accordance with the provisions of (?:that|this) section|"
                      r"\bthe evidence\b|\bE\d{1,3}\b", re.I)
_PLACE = re.compile(r"\b(?:which|what)\s+(?:province|city|area|territory)\b|\bwhere\s+(?:do|are)\s+you\b", re.I)


def ask(base: str, item: dict, timeout: float = 900.0) -> tuple[dict, float]:
    body = dict(q=item["q"], territory=item.get("territory") or "", language=item.get("language", "en"), reading_level=item.get("reading_level", "citizen"))
    req = urllib.request.Request(base.rstrip("/") + "/v1/answers", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    t = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            out = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        out = dict(outcome="http_error", status=e.code, detail=e.read().decode(errors="ignore")[:2000])
    return out, round(time.perf_counter() - t, 1)


def shown_lines(a: dict) -> list[tuple[str, dict]]:
    r = a.get("reply")
    if isinstance(r, dict):
        out = [("short", x) for x in r.get("short", [])]
        out += [(f"section:{s['heading']}", x) for s in r.get("sections", []) for x in s.get("lines", [])]
        for k in ("next_steps", "changes_if", "limits"):
            out += [(k, x) for x in r.get(k, [])]
        return out
    return [(b["kind"], c) for b in a.get("blocks", []) if b["kind"] != "coverage_limit" for c in b["claims"]]


def check(item: dict, a: dict) -> dict:
    fails = []
    cits = a.get("citations") or {}
    lines = shown_lines(a)
    used = [h for _w, x in lines for h in x.get("citations", [])]
    used += [h for b in a.get("blocks", []) if b["kind"] == "interpretation" for c in b["claims"] for h in c["citations"]]
    labels = sorted({cits[h]["label"] for h in used if h in cits and cits[h].get("label")})
    laws = sorted({re.split(r",\s*(?:s|ss|art|arts|r|rr|reg|O|para|sch|Sch)\.?\s", x)[0] for x in labels})
    if a.get("outcome") == "answer":
        for h in set(used):
            law = (cits.get(h) or {}).get("law") or {}
            if law.get("currency") == "not_current":
                fails.append(f"REPEALED_SHOWN: {cits[h].get('label')}")
        r = a.get("reply")
        if isinstance(r, dict) and not r.get("short"):
            fails.append("NO_SHORT")
        if not isinstance(r, dict) and not any(b["kind"] == "short_answer" for b in a.get("blocks", [])):
            fails.append("NO_SHORT")
        texts = [" ".join(x["text"].lower().split()) for _w, x in lines]
        if len(texts) != len(set(texts)):
            fails.append("DUPLICATE")
        nf_cited = [c for b in a.get("blocks", []) if b["kind"] == "coverage_limit" for c in b["claims"]
                    if c.get("citations")]
        if nf_cited:
            fails.append("CITED_NOT_FOUND")
        q = (r or {}).get("question") if isinstance(r, dict) else None
        qs = [q["text"]] if q else [f["question"] for f in a.get("missing_facts", [])]
        if item.get("territory") and any(_PLACE.search(x or "") for x in qs):
            fails.append("ASKS_PLACE")
        words = " ".join([x["text"] for _w, x in lines] + list((r or {}).get("not_found", []) if isinstance(r, dict)
                                                              else []) + qs)
        m = _MACHINE.search(words)
        if m:
            fails.append(f"MACHINE_WORDS: {m.group(0)!r}")
    if a.get("outcome") == "http_error":
        fails.append(f"HTTP_ERROR: {a.get('status')}")
    if a.get("outcome") == "failed":
        fails.append(f"NO_ANSWER: {a.get('code')}")
    exp = item.get("expect", "any")
    if exp != "any" and a.get("outcome") != exp:
        fails.append(f"EXPECTED_{exp.upper()}: got {a.get('outcome')}")
    for w in item.get("must_cite", []):
        if not any(w.lower() in x.lower() for x in labels):
            fails.append(f"MISSING_LAW: {w}")
    for w in item.get("must_not_cite", []):
        if any(w.lower() in x.lower() for x in labels):
            fails.append(f"WRONG_LAW: {w}")
    r = a.get("reply") if isinstance(a.get("reply"), dict) else {}
    return dict(outcome=a.get("outcome"), laws=laws, cited=labels, fails=fails,
                answer_type=r.get("answer_type"), composed=r.get("composed"),
                short=[x["text"] for x in r.get("short", [])],
                reply_lines=len(lines), by=[x.get("by") for _w, x in lines],
                timing_ms=(a.get("trail") or {}).get("timing_ms"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("base")
    ap.add_argument("questions")
    ap.add_argument("out")
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    items = json.loads(Path(a.questions).read_text(encoding="utf-8"))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    def one(item):
        ans, s = ask(a.base, item)
        (out / f"{item['id']}.json").write_text(json.dumps(dict(question=item, seconds=s, answer=ans),
                                                           ensure_ascii=False, indent=1), encoding="utf-8")
        res = dict(id=item["id"], seconds=s, **check(item, ans))
        print(f"{item['id']:<14} {res['outcome']:<10} {s:>6.1f}s  fails={res['fails']}", flush=True)
        return res
    with ThreadPoolExecutor(a.workers) as pool:
        rows = list(pool.map(one, items))
    answered = [r for r in rows if r["outcome"] == "answer"]
    summary = dict(questions=len(rows), answered=len(answered),
                   abstained=sum(r["outcome"] == "abstained" for r in rows),
                   clean=sum(not r["fails"] for r in rows),
                   fails={k: sum(1 for r in rows for f in r["fails"] if f.split(":")[0] == k)
                          for k in sorted({f.split(":")[0] for r in rows for f in r["fails"]})},
                   median_s=sorted(r["seconds"] for r in rows)[len(rows) // 2] if rows else None,
                   rows=rows)
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "rows"}, indent=1))


if __name__ == "__main__":
    main()
