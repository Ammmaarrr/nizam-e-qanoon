"""scan_articles.py -- every prototype Article's text checked for what must not be there: a column header, a heading,
a page-foot note, another Article's number, or stars from an omitted row (a reading aid)"""
import re
from pathlib import Path

rows = [ln.split(" | ") for ln in Path("/mnt/e/Nizam_e_Qanoon/.artifacts/limitation-schedule-punjab-2026-11-29/"
                                       "proto-tree.txt").read_text(encoding="utf-8").splitlines()]
BAD = re.compile(r"Description of|Time from which|Period of\s+limitation|Part\s+[IVX]+\.\s*[–—-]|DIVISION|Division|"
                 r"\d(?:Ibid|Subs|Ins|Omitted|Repealed|[IVXL]+ of \d{4})|(?:^|\s)\d{1,3}[A-Z]?\.\s*[–—]")
n = 0
for path, kind, _h, text in rows:
    if kind.startswith("article ") and BAD.search(text):
        n += 1
        m = BAD.search(text)
        print(kind, "|", text[max(0, m.start() - 60):m.end() + 60].replace("\n", " "))
print("flagged", n)
for path, kind, _h, text in rows:
    if path.endswith(".s_29"):
        print("s.29:", text[-160:])
