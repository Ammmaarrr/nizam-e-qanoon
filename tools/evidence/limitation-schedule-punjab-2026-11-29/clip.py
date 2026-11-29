"""clip.py PAGE Y0 Y1 OUT.png -- a page band rendered from the PDF (a reading aid)"""
import sys

sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon/tools/evidence/limitation-schedule-punjab-2026-11-29")
import build_readings as B  # noqa: E402
import pymupdf  # noqa: E402

page, y0, y1, out = int(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
B.line_tops(page)
B._PDF[page - 1].get_pixmap(dpi=110, clip=pymupdf.Rect(60, y0, 540, y1)).save(out)
print(out)
