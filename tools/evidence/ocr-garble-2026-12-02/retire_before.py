"""retire_before.py DOC DATE REASON [--apply] : retire every ACTIVE curation patch of DOC's observation recorded before
DATE (YYYY-MM-DD), when a whole-law page reading recorded on/after DATE re-states every page and its set-asides (D-240).
An older text patch on a re-read block would otherwise apply first and change the block, and the reading's locator (the
block's original text) would match nothing ('matched 0 blocks'). Append-only: retired_at and the reason go on the row."""
import sys

sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon")
from nizam.storage.db import connect  # noqa: E402

doc, before, reason, apply = int(sys.argv[1]), sys.argv[2], sys.argv[3], "--apply" in sys.argv
with connect() as conn, conn.cursor() as cur:
    cur.execute("""SELECT p.id, p.page_no, left(p.match_text, 60), p.created_at FROM segmentation_curation_patch p
                    WHERE p.retired_at IS NULL AND p.created_at < %s::date AND p.source_observation_id IN
                          (SELECT source_observation_id FROM instrument WHERE document_id=%s AND is_active
                              AND duplicate_of IS NULL)
                    ORDER BY p.page_no""", (before, doc))
    rows = cur.fetchall()
    for r in rows:
        print("patch", r[0], f"p{r[1]}", repr(r[2]), r[3])
        if apply:
            cur.execute("""UPDATE segmentation_curation_patch SET retired_at=now(),
                             evidence = evidence || jsonb_build_object('retired_reason', %s::text,
                                                                       'retired_by', 'claude.ocr-garble/1')
                           WHERE id=%s""", (reason, r[0]))
    if apply:
        conn.commit()
    print(len(rows), "patch(es)", "retired" if apply else "(dry run)")
