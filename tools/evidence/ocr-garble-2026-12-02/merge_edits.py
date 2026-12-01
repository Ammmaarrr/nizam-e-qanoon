"""merge_edits.py DOC : join this folder's edits-DOC-*.json page readings into one txedit file,
.artifacts/recrawl-queue/specs/edits-DOC.json (D-240). Refuses a block read twice or both read and set aside.

A block whose current text is under 12 characters cannot carry a patch (blockfix needs a locator): its reading is
joined to the previous read block on its page (a line ending a sentence: 'time.', 'the Rules.'), or to the next one
when it opens the page, and the block is set aside. The printed text and its order are unchanged."""
import json
import sys
from pathlib import Path

sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon")
from nizam.storage.db import connect  # noqa: E402

doc = sys.argv[1]
here = Path(__file__).resolve().parent
out = {"drop": [], "para": {}, "notes": {}}
for f in sorted(here.glob(f"edits-{doc}-*.json")):
    e = json.loads(f.read_text(encoding="utf-8"))
    for k, v in e.get("para", {}).items():
        assert k not in out["para"], (f.name, k)
        out["para"][k] = v
    out["drop"] += e.get("drop", [])
    for p, n in e.get("notes", {}).items():
        out["notes"][p] = (out["notes"].get(p, "") + " " + n).strip()
    for p, ov in e.get("overrides", {}).items():          # reviewed structural overrides, per page (specover.py)
        out.setdefault("overrides", {}).setdefault(p, {}).update(ov)
    for p, why in e.get("overrides_fix", {}).items():
        out.setdefault("overrides_fix", {})[p] = why
assert len(set(out["drop"])) == len(out["drop"]), "a block set aside twice"
both = {str(i) for i in out["drop"]} & set(out["para"])
assert not both, ("read and set aside", both)

with connect() as c, c.cursor() as cur:
    cur.execute("SELECT id, page_no, text FROM text_block WHERE document_id=%s ORDER BY page_no, block_no", (int(doc),))
    rows = cur.fetchall()
pages: dict = {}
for i, p, t in rows:
    pages.setdefault(p, []).append((str(i), (t or "").strip()))
dropped = {str(i) for i in out["drop"]}
joined = 0
for p, blocks in pages.items():
    live = [(i, t) for i, t in blocks if i not in dropped]
    for n, (i, t) in enumerate(live):
        if len(t) >= 12 or i not in out["para"]:
            continue
        prev = next((j for j, _ in reversed(live[:n]) if j in out["para"] and j not in dropped and len(dict(live)[j]) >= 12), None)
        if prev is not None:
            out["para"][prev] = out["para"][prev] + "\n" + out["para"].pop(i)
        else:
            nxt = next((j for j, _ in live[n + 1:] if j in out["para"] and len(dict(live)[j]) >= 12), None)
            assert nxt is not None, ("short block with no neighbour", i)
            out["para"][nxt] = out["para"].pop(i) + "\n" + out["para"][nxt]
        out["drop"].append(int(i))
        dropped.add(i)
        joined += 1
dst = Path(f"/mnt/e/Nizam_e_Qanoon/.artifacts/recrawl-queue/specs/edits-{doc}.json")
dst.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"{dst}: {len(out['para'])} blocks read, {len(out['drop'])} set aside ({joined} short blocks joined), "
      f"{len(out['notes'])} page notes")
