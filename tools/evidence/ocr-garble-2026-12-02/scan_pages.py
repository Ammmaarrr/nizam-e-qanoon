"""scan_pages.py OUT.json : classify every page holding a misread provision (docs/text-quality/garble-units.csv) as a
SCAN (its text is an OCR reading: lane E4, or a page image covering most of the page under an invisible or OCR text
layer) or BORN-DIGITAL (vector text: what the text layer says is what the publisher printed, misprints included, and
'as printed' keeps it) (D-240). Read-only on the database; opens the source PDFs."""
import collections
import csv
import json
import sys
from pathlib import Path

import pymupdf

sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon")
from nizam.storage.db import connect  # noqa: E402

U = list(csv.DictReader(open("/mnt/e/Nizam_e_Qanoon/docs/text-quality/garble-units.csv", encoding="utf-8")))
pages = collections.defaultdict(set)
for u in U:
    if u["first_page"]:
        pages[int(u["document_id"])].add(int(u["first_page"]))
out = {}
with connect() as c, c.cursor() as cur:
    cur.execute("""SELECT d.id, d.lane, b.object_key FROM document d JOIN blob b ON b.sha256=d.sha256
                    WHERE d.id = ANY(%s)""", (list(pages),))
    meta = {r[0]: (r[1], r[2]) for r in cur.fetchall()}
for doc, pgs in sorted(pages.items()):
    lane, key = meta.get(doc, (None, None))
    res = {}
    try:
        pdf = pymupdf.open(Path("/mnt/e/nizam-data") / key)
    except Exception as e:  # noqa: BLE001
        out[doc] = {"lane": lane, "error": str(e)[:80]}
        continue
    for p in sorted(pgs):
        if p < 1 or p > len(pdf):
            continue
        pg = pdf[p - 1]
        area = abs(pg.rect)
        img = sum(abs(pymupdf.Rect(i["bbox"]) & pg.rect) for i in pg.get_image_info())
        invisible = 0
        total = 0
        for b in pg.get_texttrace():
            n = len(b.get("chars", ()))
            total += n
            if b.get("type") == 3 or b.get("opacity", 1) == 0:
                invisible += n
        scan = lane == "E4" or img / area >= 0.6
        res[p] = {"scan": scan, "image_share": round(img / area, 2), "invisible_text": round(invisible / max(total, 1), 2)}
    out[doc] = {"lane": lane, "pages": res}
json.dump(out, open(sys.argv[1], "w"), indent=0)
n = collections.Counter()
for doc, v in out.items():
    for p, r in v.get("pages", {}).items():
        n[("scan" if r["scan"] else "digital", v["lane"])] += 1
print(dict(n))
print("docs with any scan page:", sum(1 for v in out.values() if any(r["scan"] for r in v.get("pages", {}).values())),
      "docs all digital:", sum(1 for v in out.values() if v.get("pages") and not any(r["scan"] for r in v["pages"].values())))
