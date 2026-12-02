"""vlm2read.py VLM_OUT_DIR DOC... : turn a document's Qwen3-VL draft (vlm.json) into a reading file to be corrected against
the page images, .artifacts/recrawl-queue/specs/read-DOC.unpinned.txt (refuses to overwrite one) (D-246, D-247).

Each page: '=== pN', a set-aside note naming what the draft read as running heads, side notes and footnotes, then the
draft's body lines. Nothing here is a reading until each page has been read against its render and corrected."""
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])
for doc in sys.argv[2:]:
    out = Path(f"/mnt/e/Nizam_e_Qanoon/.artifacts/recrawl-queue/specs/read-{doc}.unpinned.txt")
    if out.exists():
        print(doc, "exists, skipped")
        continue
    v = json.load(open(root / doc / "vlm.json", encoding="utf-8"))
    lines = [f"DOC {doc}", ""]
    for p in sorted(v["pages"], key=int):
        pg = v["pages"][p]
        aside = []
        for k, what in (("heads", "running head"), ("side_notes", "side note"), ("footnotes", "footnote")):
            val = pg.get(k)
            if val:
                val = " / ".join(val) if isinstance(val, list) else str(val)
                aside.append(f"the {what} '{val.strip()[:300]}'")
        lines.append(f"=== p{p}")
        lines.append("| set aside: " + ("; ".join(aside) if aside else "nothing beyond the body") + " [VLM DRAFT: UNCHECKED]")
        lines += [ln.rstrip() for ln in (pg.get("body") or "").splitlines() if ln.strip()]
        lines.append("")
    out.write_text("\n".join(lines), encoding="utf-8")
    print(doc, "draft reading written:", len(v["pages"]), "pages")
