"""dump_blocks.py -- every text block of doc 4006 pp15-47 with its box, one line each (a reading aid; read-only)"""
import sys
sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon")
from nizam.storage.db import connect  # noqa: E402

with connect() as c, c.cursor() as cur:
    cur.execute("""SELECT t.page_no, t.id, t.reading_order, t.x0, t.y0, t.x1, t.y1, t.text FROM text_block t
                     JOIN document d ON d.id=t.document_id AND d.is_active
                    WHERE t.document_id=4006 AND t.page_no BETWEEN 14 AND 48 ORDER BY t.reading_order""")
    for p, i, o, x0, y0, x1, y1, t in cur.fetchall():
        print(f"p{p} {i} x{x0:.0f}-{x1:.0f} y{y0:.0f}-{y1:.0f} | {(t or '').replace(chr(10), ' / ')[:110]}")
