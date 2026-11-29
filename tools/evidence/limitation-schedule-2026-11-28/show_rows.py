"""show_rows.py [labels|PAGE] -- print the rows build_readings.py reads: the label sequence, or one page's rows with
each column's text, for checking against the page's render (D-185). Read-only."""
import sys

sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon")
sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon/tools/evidence/limitation-schedule-2026-11-28")
import build_readings as br  # noqa: E402

blocks = br.load_blocks()
by_id = {b["id"]: b for b in blocks}
ov, rows, problems = br.overrides(blocks)
arg = sys.argv[1] if len(sys.argv) > 1 else "labels"
if arg == "labels":
    print(" ".join((r["marker"] + "|" if r["marker"] else "") + r["label"] for r in rows))
    for c in ov["source_reviewed_containers"]:
        n = sum(1 for s in ov["source_reviewed_grid_rows"] if s["parent_block_id"] == c["source_block_id"])
        print(c["kind"], c["label"], n)
else:
    pages = {int(x) for x in arg.split(",")}
    for s, r in zip(ov["source_reviewed_grid_rows"], rows):
        if r["page"] in pages:
            par = next(c for c in ov["source_reviewed_containers"] if c["source_block_id"] == s["parent_block_id"])
            print(f"Art. {s['label']} (marker {s.get('marker', '-')}) under {par['kind']} {par['label']}  #{s['source_block_id']}")
            for name, col in zip(("D", "P", "T"), s["cells"]):
                txt = " + ".join((by_id[i]["text"] if type(i) is int else "{" + i["text"] + "}").replace("\n", " ").strip()
                                 for i in col)
                print(f"   {name}: {txt[:300]}")
