"""check_rows.py -- the segmenter's grid-row conditions, row by row, naming the first row each one refuses"""
import sys

sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon")
sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon/tools/evidence/limitation-schedule-punjab-2026-11-29")
import build_readings as B  # noqa: E402
from nizam.corpus.segment import grid_cell_block, reviewed_grid_row_shape_ok  # noqa: E402

blocks = B.load_blocks()
by_id = {b["id"]: b for b in blocks}
ov, rows, problems = B.overrides(blocks)
app = set(ov["source_apparatus_blocks"])
cells, whole, by_anchor, pieces = set(), set(), {}, set()

for s in ov["source_reviewed_grid_rows"]:
    a = s["source_block_id"]
    why = []
    if not reviewed_grid_row_shape_ok(s):
        why.append("shape")
    ids = {grid_cell_block(v) for col in s["cells"] for v in col}
    new_whole = {v for col in s["cells"] for v in col if type(v) is int} - {a}
    new_piece = {v["block"] for col in s["cells"] for v in col if type(v) is not int}
    if new_whole & cells:
        why.append(f"whole block already a cell {sorted(new_whole & cells)}")
    if new_piece & (whole - set(by_anchor)):
        why.append(f"piece of a block whole elsewhere {sorted(new_piece & (whole - set(by_anchor)))}")
    if a in new_piece:
        why.append("own block as a piece")
    if a in cells and a not in by_anchor and a not in pieces:
        why.append("anchor already a cell")
    if ids & app:
        why.append(f"apparatus cell {sorted(ids & app)}")
    if s["source_prefix"].strip() not in by_id[a]["text"]:
        why.append("prefix not in block")
    if why:
        print(s["label"], a, why, s["cells"])
    by_anchor.setdefault(a, []).append(s)
    pieces |= new_piece
    cells |= ids
    whole |= new_whole | {a}
print("checked", len(ov["source_reviewed_grid_rows"]))
print("rows with a trailing piece of their own block:",
      [s["label"] for s in ov["source_reviewed_grid_rows"]
       if any(type(v) is dict and v["block"] == s["source_block_id"] for c in s["cells"] for v in c)])
