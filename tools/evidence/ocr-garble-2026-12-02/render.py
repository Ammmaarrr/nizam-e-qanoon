"""render.py DOC [DPI] : render every page of a document's source PDF to
.artifacts/ocr-garble-2026-12-02/renders/doc<DOC>-p<N>.png (read-only on the database), for reading the page against
its text (D-240). Prints each page's path and sha256."""
import hashlib
import sys
from pathlib import Path

import pymupdf

sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon")
from nizam.storage.db import connect  # noqa: E402

doc = int(sys.argv[1])
dpi = int(sys.argv[2]) if len(sys.argv) > 2 else 130
out = Path("/mnt/e/Nizam_e_Qanoon/.artifacts/ocr-garble-2026-12-02/renders")
out.mkdir(parents=True, exist_ok=True)
with connect() as c, c.cursor() as cur:
    cur.execute("SELECT b.object_key FROM document x JOIN blob b ON b.sha256=x.sha256 WHERE x.id=%s", (doc,))
    pdf = pymupdf.open(Path("/mnt/e/nizam-data") / cur.fetchone()[0])
for i, page in enumerate(pdf, 1):
    f = out / f"doc{doc}-p{i}.png"
    page.get_pixmap(dpi=dpi).save(f)
    print(f, hashlib.sha256(f.read_bytes()).hexdigest()[:16])
