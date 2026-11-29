"""check_shapes.py -- which built readings fail their shape checks, and on which clause (D-185 builder check)."""
import re
import sys

sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon")
sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon/tools/evidence/limitation-schedule-2026-11-28")
import build_readings as br  # noqa: E402
from nizam.corpus.segment import (reviewed_grid_row_shape_ok, reviewed_grid_label_print, reviewed_container_shape_ok,  # noqa: E402
                                  reviewed_container_text_ok, grid_cell_block)

blocks = br.load_blocks()
by_id = {b["id"]: b for b in blocks}
ov, rows, problems = br.overrides(blocks)
for s in ov["source_reviewed_grid_rows"]:
    if not reviewed_grid_row_shape_ok(s):
        why = []
        if not re.match(r"\s*" + reviewed_grid_label_print(s["label"], s.get("marker", "")), s["source_prefix"]):
            why.append("prefix/label")
        ids = [grid_cell_block(v) for c in s["cells"] for v in c]
        if len(ids) != len(set(ids)):
            why.append("repeated cell block")
        if any(not c for c in s["cells"]):
            why.append("empty column")
        if len(s["source_prefix"].strip()) < 6:
            why.append("short prefix")
        print(s["label"], s.get("marker"), repr(s["source_prefix"]), why, s["cells"])
for c in ov["source_reviewed_containers"]:
    text = "\n".join(by_id[i]["text"] for i in [c["source_block_id"]] + ([c["continued_block_id"]]
                                                                          if "continued_block_id" in c else []))
    if not reviewed_container_shape_ok(c) or not reviewed_container_text_ok(c, text):
        print("CONTAINER", c, repr(text))
