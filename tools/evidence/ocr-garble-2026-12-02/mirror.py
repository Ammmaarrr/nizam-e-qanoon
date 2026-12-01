"""mirror.py DOC PAGE [DPI] : render one page flipped left-to-right, for a page the scanner mirrored (doc 4611 p5),
so it can be read; writes .artifacts/ocr-garble-2026-12-02/renders/doc<DOC>-p<PAGE>-mirrored.png (D-240)."""
import sys
from pathlib import Path

import pymupdf

sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon")
from nizam.storage.db import connect  # noqa: E402

doc, page = int(sys.argv[1]), int(sys.argv[2])
dpi = int(sys.argv[3]) if len(sys.argv) > 3 else 160
with connect() as c, c.cursor() as cur:
    cur.execute("SELECT b.object_key FROM document x JOIN blob b ON b.sha256=x.sha256 WHERE x.id=%s", (doc,))
    pdf = pymupdf.open(Path("/mnt/e/nizam-data") / cur.fetchone()[0])
pg = pdf[page - 1]
m = pymupdf.Matrix(-dpi / 72, 0, 0, dpi / 72, 0, 0)        # x mirrored
pix = pg.get_pixmap(matrix=m)
out = Path(f"/mnt/e/Nizam_e_Qanoon/.artifacts/ocr-garble-2026-12-02/renders/doc{doc}-p{page}-mirrored.png")
pix.save(out)
print(out)
