"""compare_federal.py -- each prototype Article against the federal copy's (D-185, page-read): the same law, so a cell
put in the wrong row shows as low word similarity. Note markers and brackets are ignored. (a reading aid)"""
import difflib
import re
import sys
from pathlib import Path

sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon")
from nizam.storage.db import connect  # noqa: E402

words = lambda s: re.sub(r"\d+\[|[\[\]*]|\b\d\b", " ", s).lower().split()  # noqa: E731
pun = {k.split()[1]: t for _p, k, _h, t in (ln.split(" | ") for ln in Path(
    "/mnt/e/Nizam_e_Qanoon/.artifacts/limitation-schedule-punjab-2026-11-29/proto-tree.txt")
    .read_text(encoding="utf-8").splitlines()) if k.startswith("article ")}
with connect() as c, c.cursor() as cur:
    cur.execute("SET nzq.as_of = '2026-11-29'")
    cur.execute("""SELECT o.label, o.text_en FROM operative_provision o JOIN instrument i ON i.id=o.instrument_id
                    AND i.is_active WHERE i.document_id=4237 AND o.provision_kind='article'""")
    fed = dict(cur.fetchall())
low = []
for lab, t in pun.items():
    if lab in fed:
        r = difflib.SequenceMatcher(None, words(t), words(fed[lab] or "")).ratio()
        if r < 0.9:
            low.append((r, lab))
print("compared", sum(1 for k in pun if k in fed), "below 0.9:", len(low))
for r, lab in sorted(low)[int(sys.argv[1]) if len(sys.argv) > 1 else 0:][:25]:
    print(f"  {lab} {r:.2f}\n    P: {' '.join(words(pun[lab]))[:220]}\n    F: {' '.join(words(fed[lab]))[:220]}")
