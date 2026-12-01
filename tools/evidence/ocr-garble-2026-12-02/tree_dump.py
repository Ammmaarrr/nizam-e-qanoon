"""tree_dump.py DUMP.json [built|stored] [kinds] : print one tree of a --release-tree-dump file, path, kind, label and the
first words of its text, so a prototype's rebuilt tree can be read against the printed page (D-240)."""
import json
import sys

d = json.load(open(sys.argv[1], encoding="utf-8"))
which = sys.argv[2] if len(sys.argv) > 2 else "built"
kinds = set(sys.argv[3].split(",")) if len(sys.argv) > 3 else None
F = d["fields"]
print("fields:", F)
ix = {f: i for i, f in enumerate(F)}
rows = d[which]
print(which, len(rows), "rows")
for r in rows:
    kind = r[ix["kind"]] if "kind" in ix else ""
    if kinds and kind not in kinds:
        continue
    text = next((r[ix[f]] for f in ("text_en", "text") if f in ix), "") or ""
    path = r[ix["path"]] if "path" in ix else r[0]
    print(f"{str(path)[-40:]:40} {kind:12} {str(r[ix['label']]) if 'label' in ix else '':8} {text[:90]!r}")
