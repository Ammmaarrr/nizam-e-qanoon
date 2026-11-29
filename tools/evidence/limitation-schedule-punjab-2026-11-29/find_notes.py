"""find_notes.py -- page-foot note blocks (pp13-47) whose words the prototype tree serves inside a provision: the notes
the segmenter's footnote rule did not take (each then read on its page before it is set aside)"""
import re
import sys
from pathlib import Path

sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon")
sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon/tools/evidence/limitation-schedule-punjab-2026-11-29")
import build_readings as B  # noqa: E402
from nizam.storage.db import connect  # noqa: E402

norm = lambda s: re.sub(r"\s+", "", s)  # noqa: E731
tree = norm(Path("/mnt/e/Nizam_e_Qanoon/.artifacts/limitation-schedule-punjab-2026-11-29/proto-tree.txt")
            .read_text(encoding="utf-8"))
with connect() as c, c.cursor() as cur:
    cur.execute("""SELECT t.id, t.page_no, t.text FROM text_block t JOIN document d ON d.id=t.document_id AND d.is_active
                    WHERE t.document_id=4006 AND t.page_no BETWEEN 1 AND 47 ORDER BY t.reading_order""")
    hits = [(i, p, t) for i, p, t in cur.fetchall() if B.FOOT.match(t or "") and norm(t) and norm(t)[:40] in tree]
for i, p, t in hits:
    print(i, p, repr(t.strip()[:90]))
print("LEAKED =", [i for i, _p, _t in hits])
