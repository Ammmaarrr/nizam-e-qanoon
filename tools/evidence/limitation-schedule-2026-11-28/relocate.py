"""relocate.py IN.json OUT.json -- give re-read page readings a fresh locator line.

The recorder treats a reading whose (page, match_text, before_text) is already recorded -- retired or not -- as
carried, and records nothing (D-186: pages 20 and 30 re-read after D-185). The locator only anchors a reading to its
page, so a re-read page takes the longest other line printed exactly once on that page."""
import json
import sys

sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon")
from nizam.storage.db import connect  # noqa: E402

src, out = sys.argv[1], sys.argv[2]
rs = json.load(open(src, encoding="utf-8"))
with connect() as c, c.cursor() as cur:
    for r in rs:
        cur.execute("""SELECT match_text FROM segmentation_curation_patch p JOIN instrument i
                         ON i.source_observation_id = p.source_observation_id AND i.is_active
                        WHERE i.document_id=%s AND p.page_no=%s""", (r["document_id"], r["page_no"]))
        taken = {m for (m,) in cur.fetchall()}
        cur.execute("SELECT text FROM text_block WHERE document_id=%s AND page_no=%s", (r["document_id"], r["page_no"]))
        texts = [t or "" for (t,) in cur.fetchall()]
        lines = sorted({ln.strip() for t in texts for ln in t.split("\n") if len(ln.strip()) >= 12}, key=len, reverse=True)
        loc = next(ln for ln in lines if ln not in taken and sum(t.count(ln) for t in texts) == 1
                   and sum(ln.casefold() in t.casefold() for t in texts) == 1)
        r["match_text"] = r["before_text"] = r["after_text"] = loc
        print(r["page_no"], "->", loc)
json.dump(rs, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
