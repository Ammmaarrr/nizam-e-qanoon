"""protosec.py DUMP.json : the sections a prototype tree builds, and a count of provisions whose text still holds a
footnote's words (a footnote that leaked into the law). Used by readproto.sh (D-242)."""
import json
import re
import sys

d = json.load(open(sys.argv[1], encoding="utf-8"))
F = d["fields"]
ix = {f: i for i, f in enumerate(F)}
secs = [r[ix["label"]] for r in d["built"] if r[ix["kind"]] in ("section", "article", "rule")]
print("sections built:", secs)
pat = re.compile(r"rep\. (by|ibid)|Subs\. ibid|Statement of Objects|S\. G\. G\.|w\. e\. f\.", re.I)
leaks = [r[ix["path"]][-25:] for r in d["built"] if pat.search(r[ix["text"]] or "")]
print("footnote words in text:", len(leaks), leaks[:5])
