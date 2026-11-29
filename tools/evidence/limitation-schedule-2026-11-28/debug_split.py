"""debug_split.py BLOCK PAGE -- why a period/time block is or is not split between rows (D-185 builder check)."""
import re
import sys

sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon/tools/evidence/limitation-schedule-2026-11-28")
import build_readings as br  # noqa: E402

bid, page = int(sys.argv[1]), int(sys.argv[2])
b = next(x for x in br.load_blocks() if x["id"] == bid)
lines = br.line_tops(page)
print(repr(b["text"]), b["x0"], b["x1"], b["y0"], b["y1"])
for y, x, t in sorted(lines):
    if b["y0"] - 4 <= y <= b["y1"] + 4:
        print(f"  pdf y{y:.1f} x{x:.1f} {t!r}  in-x={b['x0'] - 3 <= x <= b['x1'] + 3}")
for ln in b["text"].split("\n"):
    print("  block line", repr(ln), re.sub(r"\s+", "", ln)[:10])
