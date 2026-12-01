"""crop.py DOC PAGE X0 Y0 X1 Y1 [DPI] : render a region of a page (fractions of its width and height) at a high
resolution, for a word a whole-page render leaves unclear (D-240). Writes .artifacts/ocr-garble-2026-12-02/renders/
doc<DOC>-p<PAGE>-crop.png."""
import sys
from pathlib import Path

import pymupdf

sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon")
from nizam.storage.db import connect  # noqa: E402

doc, page = int(sys.argv[1]), int(sys.argv[2])
fx0, fy0, fx1, fy1 = map(float, sys.argv[3:7])
dpi = int(sys.argv[7]) if len(sys.argv) > 7 else 250
with connect() as c, c.cursor() as cur:
    cur.execute("SELECT b.object_key FROM document x JOIN blob b ON b.sha256=x.sha256 WHERE x.id=%s", (doc,))
    pdf = pymupdf.open(Path("/mnt/e/nizam-data") / cur.fetchone()[0])
pg = pdf[page - 1]
r = pg.rect
clip = pymupdf.Rect(r.x0 + fx0 * r.width, r.y0 + fy0 * r.height, r.x0 + fx1 * r.width, r.y0 + fy1 * r.height)
out = Path(f"/mnt/e/Nizam_e_Qanoon/.artifacts/ocr-garble-2026-12-02/renders/doc{doc}-p{page}-crop.png")
pg.get_pixmap(dpi=dpi, clip=clip).save(out)
print(out)
