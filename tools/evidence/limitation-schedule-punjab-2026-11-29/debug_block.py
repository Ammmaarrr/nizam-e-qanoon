"""debug_block.py BLOCK -- a block's lines with their PDF position, column and assigned row (a reading aid)"""
import sys

sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon/tools/evidence/limitation-schedule-punjab-2026-11-29")
import build_readings as B  # noqa: E402

blocks = B.load_blocks()
_app, table = B.classify(blocks)
rows, _p, owner, col = B.rows_of(table)
for bid in map(int, sys.argv[1:]):
    b = next(x for x in blocks if x["id"] == bid)
    pos = B.line_positions(b, B.line_tops(b["page"]))
    for i, ln in enumerate(b["text"].split("\n")):
        o = owner.get((bid, i))
        print(bid, i, pos[i] if pos else None, col.get((bid, i)), o and o["label"], repr(ln))
    print("rows on page:", [(r["label"], round(r["top"])) for r in rows if r["page"] == b["page"]])
