"""census.py BLOCKS.json -- shapes the First Schedule's blocks take (D-185): description blocks holding more than one
Article opener, Article openers behind a note marker, and the table's period/time cells holding more than one row's
value. Read-only."""
import json
import re
import sys
from pathlib import Path

OPENER = re.compile(r"(?m)^\s*(?:(\d)\[|(\d)(?=\d{1,3}[A-Z]?\s*\.\s*[—–-]))?(\d{1,3}[A-Z]?)\s*\.\s*[—–-]")
blocks = [b for b in json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")) if 14 <= b["page"] <= 47]
for b in blocks:
    if b["x0"] >= 243:
        continue
    ms = list(OPENER.finditer(b["text"]))
    if len(ms) > 1:
        print(f"MULTI p{b['page']} #{b['id']}: {[m.group(0).strip() for m in ms]}")
    for m in ms:
        if m.group(1) or m.group(2):
            print(f"MARKED p{b['page']} #{b['id']}: {m.group(0).strip()!r} -> marker {m.group(1) or m.group(2)}, "
                  f"label {m.group(3)}")
for b in blocks:
    if 243 <= b["x0"]:
        lines = [ln for ln in b["text"].split("\n") if ln.strip() and ln.strip() not in ("..", "…")]
        vals = [ln for ln in lines if re.search(r"(?i)\b(?:days?|months?|years?|ditto)\b|^\s*\d\[", ln)]
        if b["x0"] < 368 and len(vals) > 1:
            print(f"PERIOD x2 p{b['page']} #{b['id']}: {lines}")
