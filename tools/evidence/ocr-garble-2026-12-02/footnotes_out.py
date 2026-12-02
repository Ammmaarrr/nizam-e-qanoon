"""footnotes_out.py READING.unpinned.txt : move each page's footnote lines (a run starting at the first line that opens
'N For ...', 'N Subs. ...', 'N Ins. ...', 'N The words ...', 'N Now see ...' to the page's end) out of the body and into the
page's '| set aside:' note, so the footnotes of a code book never run on as the last words of a provision (D-242).
In place. Check the pages afterwards: it moves only what it recognises."""
import re
import sys

p = sys.argv[1]
src = open(p, encoding="utf-8").read()
head, *rest = re.split(r"(?m)^(=== p\d+)[ \t]*\n", src)
out = [head]
FN = re.compile(r"^\d+ (For |Applied |Sub-clause|Sub-section|The words|The dash|Subs\.|Cl\.|Now see|Ins\.|Added|Omitted|Rep\.)")
moved = 0
for i in range(0, len(rest), 2):
    tag, body = rest[i], rest[i + 1]
    lines = body.split("\n")
    note = lines[0] if lines and lines[0].startswith("|") else None
    body_lines = lines[1:] if note is not None else lines
    k = next((j for j, ln in enumerate(body_lines) if FN.match(ln)), None)
    if k is not None:
        fn = " ".join(x.strip() for x in body_lines[k:] if x.strip())
        body_lines = body_lines[:k] + [""]
        note = (note or "| set aside:") + f"; the page's footnotes, editorial notes of the code book, kept out of the law text: '{fn}'"
        moved += 1
    out.append(f"{tag}\n" + ("\n".join([note] + body_lines) if note else "\n".join(body_lines)))
open(p, "w", encoding="utf-8").write("".join(out))
print("pages with footnotes moved:", moved)
