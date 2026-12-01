"""census.py DOC... : a law's section census against its own numbering (read-only): section and article labels in
order, numbers missing from the run, repeats, and labels that break the run ('192' among 1-40). A law whose census is
broken needs a whole-law reading, not only its flagged pages (D-240)."""
import re
import sys

sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon")
from nizam.storage.db import connect  # noqa: E402


def num(label):
    m = re.match(r"(\d+)", label or "")
    return int(m.group(1)) if m else None


with connect() as c, c.cursor() as cur:
    for doc in [int(x) for x in sys.argv[1:]]:
        cur.execute("""SELECT d.page_count, coalesce(nullif(i.display_title,''), i.short_title), i.id FROM instrument i
                         JOIN document d ON d.id=i.document_id WHERE i.document_id=%s AND i.is_active
                          AND i.duplicate_of IS NULL ORDER BY i.expression_ordinal LIMIT 1""", (doc,))
        pc, title, inst = cur.fetchone()
        cur.execute("""SELECT p.label FROM provision p WHERE p.instrument_id=%s AND p.is_active
                          AND p.kind::text IN ('section','article','rule','regulation','paragraph_unit')
                          AND nlevel(p.path) <= 6 ORDER BY p.first_page, p.ordinal""", (inst,))
        labels = [r[0] for r in cur.fetchall()]
        ns = [n for n in (num(x) for x in labels) if n is not None]
        top = max(ns) if ns else 0
        typical = sorted(ns)[int(len(ns) * 0.9)] if ns else 0
        odd = [x for x in labels if num(x) and num(x) > typical * 2 + 5]
        missing = sorted(set(range(1, typical + 1)) - set(ns)) if typical else []
        rep = sorted({x for x in labels if labels.count(x) > 1})
        broken = bool(odd or len(missing) > max(2, typical * 0.1) or rep)
        print(f"{doc} {pc}p {'BROKEN' if broken else 'ok'} units={len(labels)} run=1..{typical} missing={missing[:15]}"
              f"{'…' if len(missing) > 15 else ''} repeats={rep[:6]} odd={odd[:6]} | {title[:60]}")
