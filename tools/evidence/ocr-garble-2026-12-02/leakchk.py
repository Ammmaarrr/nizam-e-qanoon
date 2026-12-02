import json, re, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
F = d["fields"]; ix = {f: i for i, f in enumerate(F)}
pat = re.compile(r"rep\. (by|ibid)|Subs\. ibid|For Statement of Objects|S\. G\. G\.|Now see|see G\.N\.|w\. e\. f\.", re.I)
n = 0
for r in d["built"]:
    t = r[ix["text"]] or ""
    m = pat.search(t)
    if m:
        n += 1
        print("LEAK?", r[ix["path"]][-30:], r[ix["kind"]], r[ix["label"]], "|", t[max(0, m.start() - 60): m.start() + 80])
print(n, "provisions with footnote words in their text")
