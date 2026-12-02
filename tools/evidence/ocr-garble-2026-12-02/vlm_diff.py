"""vlm_diff.py VLM_OUT_DIR OUT.json [DOC...] : compare each page's Qwen3-VL draft (vlm.json "body") with the page's current
text (its text blocks) word by word (D-246). Read-only.

Per page: the words both readings share in order (difflib over lower-cased word tokens), and each disagreement as
(current words, draft words). A disagreement is classed:
  - 'misread'   the current word is not a known clean word and the draft's is (the draft repairs a garble);
  - 'draft'     the current word is known and the draft's is not (the VLM misread or invented);
  - 'both'      both readings are words the corpus knows (a real difference: read the image);
  - 'furniture' the current side is page furniture the draft leaves out (running heads, folios), or the reverse.
A page whose disagreements are all 'misread' can take the draft as its reading; every other disagreement is read against
the page image before anything is recorded (D-076's rule: the VLM is a reader to check, never the source)."""
import json
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon")
from nizam.storage.db import connect  # noqa: E402

VOCAB = None


def vocab():
    global VOCAB
    if VOCAB is None:
        import csv  # noqa: F401
        from tools.text_quality import Lexicon  # noqa: F401
        VOCAB = set(open("/mnt/e/nizam-data/ocr/kaggle/vocab.txt", encoding="utf-8").read().split())
    return VOCAB


TOK = re.compile(r"[A-Za-z]+|\d+")
HEAD = re.compile(r"gazette|extraordinary|registered|price|part[- ]?[ivx]+|page", re.I)


def toks(s):
    return [t.lower() for t in TOK.findall(s or "")]


def known(w):
    return w.isdigit() or w in vocab() or len(w) <= 2


def main():
    root, out = Path(sys.argv[1]), Path(sys.argv[2])
    want = {int(x) for x in sys.argv[3:]}
    res = {}
    with connect() as c, c.cursor() as cur:
        for f in sorted(root.glob("*/vlm.json")):
            doc = int(f.parent.name.split("-")[0])
            if want and doc not in want:
                continue
            v = json.load(open(f, encoding="utf-8"))
            pages = {}
            for p, pg in v["pages"].items():
                cur.execute("""SELECT string_agg(t.text, E'\\n' ORDER BY t.reading_order) FROM text_block t
                                 JOIN document d ON d.id=t.document_id AND d.is_active
                                WHERE t.document_id=%s AND t.page_no=%s""", (doc, int(p)))
                a, b = toks(cur.fetchone()[0]), toks(pg.get("body"))
                sm = SequenceMatcher(None, a, b, autojunk=False)
                diffs, cls = [], {"misread": 0, "draft": 0, "both": 0, "furniture": 0}
                for op, i1, i2, j1, j2 in sm.get_opcodes():
                    if op == "equal":
                        continue
                    x, y = a[i1:i2], b[j1:j2]
                    if (not y and all(HEAD.search(w) or w.isdigit() for w in x)) or (not x and all(w.isdigit() for w in y)):
                        k = "furniture"
                    elif x and y and not any(known(w) for w in x) and all(known(w) for w in y):
                        k = "misread"
                    elif x and all(known(w) for w in x) and y and not all(known(w) for w in y):
                        k = "draft"
                    else:
                        k = "both"
                    cls[k] += 1
                    diffs.append([k, " ".join(x)[:120], " ".join(y)[:120]])
                pages[p] = {"words_current": len(a), "words_draft": len(b), "agree": round(sm.ratio(), 3),
                            "classes": cls, "diffs": diffs}
            res[doc] = pages
    out.write_text(json.dumps(res, indent=0, ensure_ascii=False), encoding="utf-8")
    tot = {"misread": 0, "draft": 0, "both": 0, "furniture": 0}
    pg = clean = 0
    for d in res.values():
        for p in d.values():
            pg += 1
            for k in tot:
                tot[k] += p["classes"][k]
            clean += (p["classes"]["draft"] == 0 and p["classes"]["both"] == 0)
    print(f"docs {len(res)} pages {pg}; pages needing no image read: {clean}; disagreements {tot}")


if __name__ == "__main__":
    main()
