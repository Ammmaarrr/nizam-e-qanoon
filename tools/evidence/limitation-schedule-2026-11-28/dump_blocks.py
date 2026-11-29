"""dump_blocks.py DOC FIRST LAST -- the text blocks of pages FIRST..LAST of a document with their positions, and a
120 dpi render of each page (.artifacts/limitation-schedule-2026-11-28/renders), for reading a schedule table against
its page (D-185). Read-only on the database."""
import json
import sys
from pathlib import Path

import pymupdf

sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon")
from nizam.storage.db import connect  # noqa: E402

ROOT = Path("/mnt/e/Nizam_e_Qanoon")
REL = ".artifacts/limitation-schedule-2026-11-28"


def main() -> int:
    doc, first, last = (int(a) for a in sys.argv[1:4])
    (ROOT / REL / "renders").mkdir(parents=True, exist_ok=True)
    with connect() as c, c.cursor() as cur:
        cur.execute("""SELECT t.id, t.page_no, t.reading_order, t.x0, t.y0, t.x1, t.y1, t.text, pg.width, pg.height
                         FROM text_block t JOIN page pg ON pg.document_id=t.document_id AND pg.page_no=t.page_no
                        WHERE t.document_id=%s AND t.page_no BETWEEN %s AND %s ORDER BY t.reading_order""",
                    (doc, first, last))
        rows = cur.fetchall()
        cur.execute("SELECT b.object_key FROM document x JOIN blob b ON b.sha256=x.sha256 WHERE x.id=%s", (doc,))
        pdf = pymupdf.open(Path("/mnt/e/nizam-data") / cur.fetchone()[0])
    blocks = [dict(id=i, page=p, order=o, x0=round(float(x0), 1), y0=round(float(y0), 1), x1=round(float(x1), 1),
                   y1=round(float(y1), 1), text=t or "", width=float(w), height=float(h))
              for i, p, o, x0, y0, x1, y1, t, w, h in rows]
    (ROOT / REL / f"blocks-{doc}-p{first}-{last}.json").write_text(json.dumps(blocks, ensure_ascii=False, indent=0),
                                                                    encoding="utf-8")
    for p in range(first, last + 1):
        out = ROOT / REL / "renders" / f"doc{doc}-p{p}.png"
        if not out.exists():
            pdf[p - 1].get_pixmap(dpi=120).save(out)
    for b in blocks:
        print(f"p{b['page']} #{b['id']} x{b['x0']:.0f}-{b['x1']:.0f} y{b['y0']:.0f}-{b['y1']:.0f} | "
              + b["text"].replace("\n", " / ")[:110])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
