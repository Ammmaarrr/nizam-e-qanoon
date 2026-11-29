"""find_notes.py -- footnote text the prototype tree serves inside a provision of doc 4237 (D-185 check)."""
import re
from pathlib import Path

NOTE = re.compile(r"(?:^|\s)\d{1,2}\s?(?:Subs\.|Ins\.|Added|Omitted|The original|The words|See foot|Article \d+\w? (?:omitted|"
                  r"which|ins)|Rep\. by)")
for line in Path("/mnt/e/Nizam_e_Qanoon/.artifacts/limitation-schedule-2026-11-28/proto-tree.txt").read_text(
        encoding="utf-8").splitlines():
    path, _k, _h, text = (line.split(" | ", 3) + ["", "", ""])[:4]
    for m in NOTE.finditer(text):
        print(path.split(".")[-1], "|", text[max(0, m.start() - 40):m.start() + 120])
