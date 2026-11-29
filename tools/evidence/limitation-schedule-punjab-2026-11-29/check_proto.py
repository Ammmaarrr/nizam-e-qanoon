"""check_proto.py -- the prototype tree against the law: every Article has a period, labels match the federal copy's
(plus Punjab's own), the body outside the schedule is unchanged against the live tree, and named rows read right"""
import re
import sys
from pathlib import Path

sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon")
from nizam.storage.db import connect  # noqa: E402

ROOT = Path("/mnt/e/Nizam_e_Qanoon")
proto = [ln.split(" | ") for ln in (ROOT / ".artifacts/limitation-schedule-punjab-2026-11-29/proto-tree.txt")
         .read_text(encoding="utf-8").splitlines()]
arts = [(p, k.split()[1], t) for p, k, _h, t in proto if k.startswith("article ")]
VALUE = re.compile(r"(?i)(?:One|Two|Three|Six|Seven|Ten|Twelve|Fifteen|Twenty|Thirty|Sixty|Ninety)\s+(?:years?|months?|days?)")
print("articles", len(arts))
nop = [lab for _p, lab, t in arts if not VALUE.search(t)]
print("no period:", nop)
with connect() as c, c.cursor() as cur:
    cur.execute("""SELECT p.label FROM provision p JOIN instrument i ON i.id=p.instrument_id AND i.is_active
                    WHERE i.document_id=4237 AND p.is_active AND p.kind='article' ORDER BY p.ordinal""")
    fed = [r[0] for r in cur.fetchall()]
    # the live Punjab body (outside the schedule): path -> text, as at today
    cur.execute("SET nzq.as_of = '2026-11-29'")
    cur.execute("""SELECT o.path::text, o.provision_kind::text, o.label, coalesce(o.text_en,'') FROM operative_provision o
                    JOIN instrument i ON i.id=o.instrument_id AND i.is_active
                   WHERE i.document_id=4006 AND o.path::text !~ 'sch_' ORDER BY o.ordinal""")
    live = {p: (k, lab, t) for p, k, lab, t in cur.fetchall()}
labs = [lab for _p, lab, _t in arts]
print("only federal:", [x for x in fed if x not in labs], " only Punjab:", [x for x in labs if x not in fed])
body = {p: (k.split()[0], k.split()[1] if len(k.split()) > 1 else "", t) for p, k, _h, t in proto if "sch_" not in p}
norm = lambda s: re.sub(r"\s+", " ", s).strip()  # noqa: E731
changed = [p for p in body if p in live and norm(body[p][2]) != norm(live[p][2])]
print("body units: proto", len(body), "live", len(live), "| only proto", [p for p in body if p not in live][:12],
      "| only live", [p for p in live if p not in body][:12], "| text changed", changed[:12])
for p in changed[:6]:
    print("  CHANGED", p, "\n    live :", norm(live[p][2])[:300], "\n    proto:", norm(body[p][2])[:300])
for lab in sys.argv[1:]:
    for p, la, t in arts:
        if la == lab:
            print(f"Art {lab} [{p.split('.')[-2]}]: {norm(t)[:330]}")
