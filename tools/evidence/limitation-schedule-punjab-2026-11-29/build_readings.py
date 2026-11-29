"""build_readings.py [--proto] [OUT.json] -- page readings that rebuild the First Schedule of the Limitation Act 1908,
Punjab copy (document 4006, released), D-186. Read-only on the database.

What the pages print (renders: .artifacts/limitation-schedule-punjab-2026-11-29/renders, read page by page):
  * p15 'THE FIRST SCHEDULE' / '(See section 3.) First Division: Suits.', then a three-column table: description
    (x0 < 296), period (296 <= x0 < 345) and 'Time from which period begins to run' (x0 >= 345). The Second Division
    (Appeals, p40) and Third Division (Applications, p41) follow; the First Division prints Parts I-X. The Second and
    Third Schedules (p47) are repealed stubs.
  * Unlike the federal copy (D-185), the text layer often sets one row's cells, or two rows', in ONE block: '24.– For
    compensation for libel. / 10[One year]. / When the libel is published.'; 'Two years. When the perversion ... /
    33.– Under the ...' (Article 32's period and time, then Article 33's description); 'Part V.– Two Years / 32.– ...'
    (a Part heading leading a row). So every printed LINE is read: its column from its x, its row from its place:
      - a description line opens a row at its printed number, else continues the row above it;
      - a period line ('N[Three years].', 'Thirty days.') belongs to the row whose number is level with it;
      - any other period/time line continues the row its block was giving, or the row level with it;
      - lines above a page's first row continue the last row of the page before.
    A block whose lines all belong to one row is that row's whole cell; otherwise each run of lines is an exact piece.
  * Omitted Articles print as their number and stars ('4[4.– * * *]', '6[46.–* * *] 47.– By any person ...'): set
    aside, the omission is the footnote's. A centred '5[* * * *]' is the omitted heading 'Part IV.– One year'.
  * Page-foot notes ('1Ibid.', '2Substituted for ...', '1V of 1908.') are the segmenter's footnote rule's.
The rows: `source_reviewed_grid_rows` kind `article`; the headings: `source_reviewed_containers`; set-asides:
`source_apparatus_blocks` and `source_reviewed_grid_apparatus`; the schedule headings: `source_schedule_heading_blocks`."""
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon")
from nizam.storage.db import connect  # noqa: E402

ROOT = Path("/mnt/e/Nizam_e_Qanoon")
DOC = 4006
REL = ".artifacts/limitation-schedule-punjab-2026-11-29/renders"
FIRST, LAST = 15, 47
DESC_MAX, TIME_MIN = 296.0, 345.0
SCHEDULE = 547597                      # 'THE FIRST SCHEDULE' (p15)
END_BLOCK = 548277                     # '2[THE SECOND SCHEDULE.– ...' (p47): the First Schedule's table ends above it
HEADERS = [547599, 547600, 548135, 548136, 548169]     # the column headers ('Description of suit.', 'Time from which')

# Divisions and Parts as printed: (block, kind, label, heading, parent, apparatus, text-when-it-leads-a-row)
CONTAINERS = [
    (547598, "division", "FIRST DIVISION", "Suits.", SCHEDULE, ["(See section 3.)"], None),
    (547601, "part", "I", "Thirty days.", 547598, [], None),
    (547605, "part", "II", "Ninety days.", 547598, [], None),
    (547609, "part", "III", "Six months.", 547598, [], None),
    (547613, "part", "IV", "One year.", 547598, ["5[", "]"], None),
    (547720, "part", "V", "Two Years", 547598, [], "lead"),
    (547738, "part", "VI", "Three Years.", 547598, [], None),
    (547986, "part", "VII", "Six years.", 547598, [], None),
    (548003, "part", "VIII", "Twelve years.", 547598, [], None),
    (548109, "part", "IX", "Thirty years.", 547598, [], None),
    (548115, "part", "X", "Sixty years.", 547598, [], None),
    (548134, "division", "SECOND DIVISION", "APPEALS", SCHEDULE, [], None),
    (548168, "division", "THIRD DIVISION", "APPLICATIONS.", SCHEDULE,
     ["Description of application.", "Period of", "limitation."], None),
]

# page-foot notes the segmenter's footnote rule did not take, served inside a provision (find_notes.py; each read on its
# page): the short Act citations ('1V of 1908.', '7XII of 1855.'), p13 '3IX of 1872. Now the Contract Act ...' and
# '4Renumbered by ...', p42 '2The expression ... was repealed', and three in the body (pp4, 10)
LEAKED_NOTES = [547444, 547538, 547541, 547584, 547585, 547586, 547593, 547614, 547616, 547633, 547652, 547655, 547699,
                547701, 547730, 547772, 547777, 547995, 548151, 548155, 548158, 548182, 548183, 548185, 548188, 548202,
                548218, 548238, 548258, 548260, 548269]
# p13: the note number '3.' printed after 'Indian Contract Act, 1872' in s.29(1) is a block of its own, which the
# segmenter read as section 3 (s.29's sub-sections (2)-(4) then hung under it): it is s.29's own text
TEXT_UNITS = [{"source_block_id": 547577, "kind": "section", "label": "3"}]

OPENER = re.compile(r"^\s*(?:(\d{1,2})\[)?(\d{1,3})(?:-?([A-Z]))?\s*\.\s*(?:[–—-]|(?=\s+[A-Z][a-z]))")
VALUE = re.compile(r"(?i)^\s*(?:\d{1,2}\[)?(?:One|Two|Three|Six|Seven|Ten|Twelve|Fifteen|Twenty|Thirty|Sixty|Ninety)"
                   r"\s+(?:years?|months?|days?)\b")
STARS = re.compile(r"^[\s*\d\[\].–—-]*\*[\s*\[\].]*$")
FOOT = re.compile(r"^\s*\d{1,2}\s*(?:Ibid|Subs|Ins|Added|Omitted|Om\.|Repealed|Rep\.|Renumbered|The word|The expression|"
                  r"The original|See |[IVXLC]+ of \d{4})")
_PDF = None


def line_tops(page: int) -> list[tuple[float, float, str]]:
    """(y0, x0, text) of every printed line on the page, from the PDF itself"""
    global _PDF
    if _PDF is None:
        import pymupdf
        with connect() as c, c.cursor() as cur:
            cur.execute("SELECT b.object_key FROM document x JOIN blob b ON b.sha256=x.sha256 WHERE x.id=%s", (DOC,))
            _PDF = pymupdf.open(Path("/mnt/e/nizam-data") / cur.fetchone()[0])
    out = []
    for blk in _PDF[page - 1].get_text("dict")["blocks"]:
        for ln in blk.get("lines", []):
            text = "".join(s["text"] for s in ln["spans"])
            if text.strip():
                out.append((ln["bbox"][1], ln["bbox"][0], text))
    return out


def load_blocks() -> list[dict]:
    with connect() as c, c.cursor() as cur:
        cur.execute("""SELECT t.id, t.page_no, t.reading_order, t.x0, t.y0, t.x1, t.y1, t.text FROM text_block t
                         JOIN document d ON d.id=t.document_id AND d.is_active
                        WHERE t.document_id=%s AND t.page_no BETWEEN %s AND %s ORDER BY t.reading_order""",
                    (DOC, FIRST, LAST))
        return [dict(id=i, page=p, order=o, x0=float(x0), y0=float(y0), x1=float(x1), y1=float(y1), text=t or "")
                for i, p, o, x0, y0, x1, y1, t in cur.fetchall()]


def line_positions(b: dict, lines: list) -> list | None:
    """[(y, x) or None] for each of the block's text lines, matched in order to the PDF's printed lines"""
    pdf = sorted((round(y, 0), x, t) for y, x, t in lines
                 if b["y0"] - 2 <= y <= b["y1"] + 2 and b["x0"] - 3 <= x <= b["x1"] + 3)
    out, used, prev = [], set(), (-1.0, -1.0)
    for ln in b["text"].split("\n"):
        if not ln.strip():
            out.append(None)
            continue
        key = re.sub(r"\s+", "", ln)[:10]
        cands = [i for i in range(len(pdf)) if i not in used and re.sub(r"\s+", "", pdf[i][2]).startswith(key)]
        # the text layer reads a block in printed order: a word-line ('a', 'the') is the first match AFTER the line
        # before it (same line further right, or a lower line), never an earlier one elsewhere in the block
        after = [i for i in cands if pdf[i][0] > prev[0] + 2 or (abs(pdf[i][0] - prev[0]) <= 2 and pdf[i][1] > prev[1])]
        # a whole-line match first: 'dispossessed of immoveable property,' is not the time column's 'dispossession.'
        whole = re.sub(r"\s+", "", ln)
        exact = [i for i in after if re.sub(r"\s+", "", pdf[i][2]) == whole]
        k = (exact or after or cands or [None])[0]
        if k is None:
            return None
        used.add(k)
        prev = (pdf[k][0], pdf[k][1])
        out.append(prev)
    return out


def col_of(x: float) -> int:
    return 0 if x < DESC_MAX else (1 if x < TIME_MIN else 2)


def classify(blocks: list[dict]):
    """(apparatus block ids, table blocks) between the schedule heading and the Second Schedule"""
    container_ids = {c[0] for c in CONTAINERS if c[6] is None}
    start = next(b["order"] for b in blocks if b["id"] == SCHEDULE)
    end = next(b["order"] for b in blocks if b["id"] == END_BLOCK)
    apparatus, table = list(HEADERS) + list(LEAKED_NOTES), []
    for b in blocks:
        if not (start < b["order"] < end) or b["id"] in container_ids or b["id"] in HEADERS:
            continue
        if FOOT.match(b["text"]):
            continue
        if STARS.match(b["text"]):
            # an omitted Article's number and stars, or a centred omitted heading: set aside. Stars INSIDE a row's
            # words ('3[* * * *].' in Article 5) are printed law and stay -- they sit left of the centre column
            if OPENER.match(b["text"]) or b["x0"] >= 250:
                apparatus.append(b["id"])
                continue
        table.append(b)
    return apparatus, table


def rows_of(table: list[dict]):
    """every printed line assigned (row, column); rows in printed order with their opener"""
    rows, problems = [], []
    by_page = defaultdict(list)
    for b in table:
        by_page[b["page"]].append(b)
    line_owner = {}                                   # (block id, line index) -> row
    line_col = {}
    apparatus_pieces = []                             # (block, text) set aside inside a row's block
    for p in sorted(by_page):
        pb = sorted(by_page[p], key=lambda b: b["order"])
        lines = line_tops(p)
        pos = {}
        for b in pb:
            pp = line_positions(b, lines)
            if pp is None:
                problems.append(f"p{p} block {b['id']}: lines not matched to the PDF")
                pp = [None if not ln.strip() else (b["y0"], b["x0"]) for ln in b["text"].split("\n")]
            pos[b["id"]] = pp
        # openers on this page, in printed order (top, then x)
        page_rows = []
        for b in pb:
            tl = b["text"].split("\n")
            for i, ln in enumerate(tl):
                if pos[b["id"]][i] is None or col_of(pos[b["id"]][i][1]) != 0:
                    continue
                m = OPENER.match(ln)
                if not m:
                    continue
                marker, num, letter = m.group(1), m.group(2), m.group(3)
                label = num + (letter or "")
                rest = ln[m.end():] + "\n" + "\n".join(tl[i + 1:i + 8])
                omitted = bool(re.fullmatch(r"[\s*\]\.]*", ln[m.end():])) and bool(
                    re.match(r"^[\s*\]\.]*(?:\n|$)", "\n".join(tl[i + 1:]) + "\n")) and "*" in rest[:60]
                row = dict(label=label, marker=(marker + "[") if marker else "", block=b["id"], line=i,
                           top=pos[b["id"]][i][0], page=p, prefix=ln.strip()[:40], omitted=omitted, cells=[])
                page_rows.append(row)
        page_rows.sort(key=lambda r: (r["top"], [x["order"] for x in pb if x["id"] == r["block"]][0], r["line"]))
        prev_last = rows[-1] if rows else None
        rows.extend(page_rows)

        def above(y, tol):
            cand = [r for r in page_rows if r["top"] <= y + tol]
            return cand[-1] if cand else prev_last

        def level(y):
            cand = [r for r in page_rows if abs(r["top"] - y) <= 20]
            return min(cand, key=lambda r: abs(r["top"] - y)) if cand else above(y, 15)

        openers = {(r["block"], r["line"]): r for r in page_rows}
        for b in pb:
            tl = b["text"].split("\n")
            cur0 = cur1 = omit = None
            for i, ln in enumerate(tl):
                if pos[b["id"]][i] is None:
                    continue
                y, x = pos[b["id"]][i]
                c = col_of(x)
                # an omitted Article's stars run across the row's columns ('3[150A.–* * * * * * ]'): they are its own
                if omit is not None and re.fullmatch(r"[\s*\]\.]*", ln):
                    line_owner[(b["id"], i)] = omit
                    line_col[(b["id"], i)] = 0
                    continue
                omit = None
                if (b["id"], i) in openers and openers[(b["id"], i)]["omitted"]:
                    omit = openers[(b["id"], i)]
                if c == 0:
                    if (b["id"], i) in openers:
                        cur0 = openers[(b["id"], i)]
                    elif cur0 is None:
                        cur0 = above(y, 2)
                    owner = cur0
                else:
                    if VALUE.match(ln):
                        cur1 = level(y)
                    elif cur1 is None:
                        cur1 = level(y) if c == 2 else above(y, 15)
                    owner = cur1
                line_owner[(b["id"], i)] = owner
                line_col[(b["id"], i)] = c
    return rows, problems, line_owner, line_col


def runs_of(b: dict, line_owner: dict, line_col: dict):
    """[(owner, text, first column, start line, end line)] -- maximal runs of the block's lines with one owner"""
    tl = b["text"].split("\n")
    owners = [line_owner.get((b["id"], i)) for i in range(len(tl))]
    for i in range(len(tl)):                          # blank lines go with the line before them
        if owners[i] is None:
            owners[i] = owners[i - 1] if i else next((o for o in owners if o is not None), None)
    out = []
    for i, ln in enumerate(tl):
        if out and out[-1][0] is owners[i]:
            out[-1][3].append(i)
        else:
            out.append([owners[i], None, None, [i]])
    res = []
    for o, _t, _c, idx in out:
        text = "\n".join(tl[k] for k in idx).strip()
        if not text:
            continue
        cols = [line_col[(b["id"], k)] for k in idx if (b["id"], k) in line_col]
        res.append(dict(owner=o, text=text, col=cols[0] if cols else 0, lines=idx))
    return res


def parent_of(row: dict, by_id: dict) -> int:
    """the Part or Division the row sits under: the last container printed above the row's number"""
    key = (row["page"], row["top"])
    above = [c for c in CONTAINERS if (by_id[c[0]]["page"], by_id[c[0]]["y0"]) < key]
    if not above:
        raise SystemExit(f"Article {row['label']} has no container")
    last = above[-1]
    if last[1] == "division" and last[2] == "FIRST DIVISION":
        raise SystemExit(f"Article {row['label']} has no Part")
    return last[0]


def overrides(blocks: list[dict]):
    by_id = {b["id"]: b for b in blocks}
    apparatus, table = classify(blocks)
    rows, problems, line_owner, line_col = rows_of(table)
    # the number sequence: every printed Article in order (a row printed out of sequence is a misread opener)
    prev = None
    for r in rows:
        n = int(re.match(r"\d+", r["label"]).group())
        if prev is not None and not (prev <= n <= prev + 2):
            problems.append(f"p{r['page']} Article {r['label']} after {prev}: out of sequence")
        prev = n
    cells = {id(r): defaultdict(list) for r in rows}
    grid_apparatus = []
    lead_container = {c[0]: c for c in CONTAINERS if c[6] == "lead"}
    for b in table:
        runs = runs_of(b, line_owner, line_col)
        owners = {id(rn["owner"]) for rn in runs}
        # (an omitted Article's stars opening the block, '6[46.–* * *]' above '47.– ...', are its lead, set aside)
        anchored = [r for r in rows if r["block"] == b["id"] and not r["omitted"]]
        if b["id"] in lead_container:
            # the heading's lines lead the block; the rows' runs follow
            pass
        if not anchored:
            if len(owners) == 1 and runs and runs[0]["owner"] is not None:
                o = runs[0]["owner"]
                if o["omitted"]:
                    problems.append(f"p{b['page']} block {b['id']}: cell of omitted Article {o['label']}")
                cells[id(o)][runs[0]["col"]].append(b["id"])
            else:
                for rn in runs:
                    if rn["owner"] is None:
                        problems.append(f"p{b['page']} block {b['id']}: no row for {rn['text'][:30]!r}")
                        continue
                    cells[id(rn["owner"])][rn["col"]].append({"block": b["id"], "text": rn["text"]})
            continue
        # an anchor block: its rows each take the text from their number to the next row's; what precedes the first
        # number must be the pieces of earlier rows, a heading, or an omitted Article's stars
        first_line = min(r["line"] for r in anchored)
        for rn in runs:
            if rn["lines"][-1] < first_line:
                if b["id"] in lead_container and rn["owner"] is None or (
                        b["id"] in lead_container and rn["text"].startswith("Part")):
                    continue                           # the heading's piece (the container reading names it)
                if rn["owner"] is None:
                    problems.append(f"p{b['page']} block {b['id']}: lead with no row {rn['text'][:30]!r}")
                elif rn["owner"]["omitted"]:
                    grid_apparatus.append({"block": b["id"], "text": rn["text"]})
                else:
                    cells[id(rn["owner"])][rn["col"]].append({"block": b["id"], "text": rn["text"]})
            elif rn["owner"] is not None and rn["owner"]["block"] != b["id"]:
                problems.append(f"p{b['page']} block {b['id']}: Article {rn['owner']['label']}'s words inside "
                                f"another row's text: {rn['text'][:40]!r}")
        for r in anchored:
            cells[id(r)][0].insert(0, b["id"])
    specs = []
    for r in rows:
        if r["omitted"]:
            continue
        cs = cells[id(r)]
        # the row's first block prints its period/time AFTER its description's first lines, and the description goes
        # on in later blocks (p41 '161.– For a review of judgment by a / 1[*] / 4[Fifteen days]. / The date of the
        # decree', p42 'Court of Small Causes ...'): those trailing lines are the row's later cell, a piece of its own
        # block (the segmenter's one-trailing-piece rule), so the description reads whole before the period
        if any(v != r["block"] for v in cs.get(0, [])) and sum(1 for x in rows if x["block"] == r["block"]
                                                             and not x["omitted"]) == 1:
            atl = by_id[r["block"]]["text"].split("\n")
            mine = [i for i in range(r["line"], len(atl)) if line_owner.get((r["block"], i)) is r]
            col0 = [i for i in mine if line_col.get((r["block"], i)) == 0]
            tail = [i for i in mine if col0 and i > col0[-1] and line_col.get((r["block"], i), 0) > 0]
            if tail and tail == list(range(tail[0], tail[-1] + 1)) and not "".join(atl[tail[-1] + 1:]).strip():
                text = "\n".join(atl[tail[0]:tail[-1] + 1]).strip()
                cs[line_col[(r["block"], tail[0])]].append({"block": r["block"], "text": text})
        order = lambda v: (by_id[v if type(v) is int else v["block"]]["page"],  # noqa: E731
                           by_id[v if type(v) is int else v["block"]]["order"],
                           0 if type(v) is int else by_id[v["block"]]["text"].index(v["text"]))
        cols = []
        for k in (0, 1, 2):
            vals = [v for v in cs.get(k, []) if v != r["block"]]
            if k == 0:
                vals = [v for v in vals if not (type(v) is dict and v["block"] == r["block"])]
            vals = sorted(dict.fromkeys(json.dumps(v) for v in vals), key=lambda s: order(json.loads(s)))
            vals = [json.loads(s) for s in vals]
            if k == 0:
                vals = [r["block"]] + vals
            if vals:
                cols.append(vals)
        if len(cols) < 2:
            # its period and time printed in its own block, in column order: one cell
            anchor_text = by_id[r["block"]]["text"]
            if not any(VALUE.match(ln) for ln in anchor_text.split("\n")):
                problems.append(f"p{r['page']} Article {r['label']}: no period cell")
        s = dict(source_block_id=r["block"], source_prefix=r["prefix"], label=r["label"], kind="article",
                 parent_block_id=parent_of(r, by_id), cells=cols)
        if r["marker"]:
            s["marker"] = r["marker"]
        specs.append(s)
    conts = []
    for c in CONTAINERS:
        e = dict(source_block_id=c[0], kind=c[1], label=c[2], heading=c[3], parent_block_id=c[4], apparatus=c[5])
        if c[6] == "lead":
            tl = by_id[c[0]]["text"]
            first = next(r for r in rows if r["block"] == c[0])
            at = sum(len(x) + 1 for x in tl.split("\n")[:first["line"]])
            e["text"] = tl[:at].strip()
        conts.append(e)
    ov = {"source_schedule_heading_blocks": [SCHEDULE, 548277, 548278], "source_reviewed_containers": conts,
          "source_apparatus_blocks": apparatus, "source_reviewed_grid_rows": specs, "source_text_units": TEXT_UNITS}
    if grid_apparatus:
        ov["source_reviewed_grid_apparatus"] = grid_apparatus
    return ov, rows, problems


def render(page: int) -> tuple[str, str]:
    (ROOT / REL).mkdir(parents=True, exist_ok=True)
    path = f"{REL}/doc{DOC}-p{page}.png"
    if not (ROOT / path).exists():
        line_tops(page)
        _PDF[page - 1].get_pixmap(dpi=120).save(ROOT / path)
    return path, hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def readings(ov: dict) -> list[dict]:
    """one reading per page: every structural entry whose block (a row's: its first block) is printed there"""
    with connect() as c, c.cursor() as cur:
        cur.execute("SELECT id, page_no, text FROM text_block WHERE document_id=%s AND page_no BETWEEN 1 AND %s",
                    (DOC, LAST))
        all_blocks = {i: dict(id=i, page=p, text=t or "") for i, p, t in cur.fetchall()}
    by_page = defaultdict(list)
    for b in all_blocks.values():
        by_page[b["page"]].append(b)
    page_of = lambda i: all_blocks[i]["page"]  # noqa: E731
    keys = defaultdict(lambda: defaultdict(list))
    extra = defaultdict(set)
    for s in ov["source_reviewed_grid_rows"]:
        p = page_of(s["source_block_id"])
        keys[p]["source_reviewed_grid_rows"].append(s)
        extra[p] |= {page_of(c if type(c) is int else c["block"]) for col in s["cells"] for c in col} - {p}
    for e in ov["source_reviewed_containers"]:
        keys[page_of(e["source_block_id"])]["source_reviewed_containers"].append(e)
    for i in ov["source_apparatus_blocks"]:
        keys[page_of(i)]["source_apparatus_blocks"].append(i)
    for e in ov.get("source_reviewed_grid_apparatus", []):
        keys[page_of(e["block"])]["source_reviewed_grid_apparatus"].append(e)
    for i in ov["source_schedule_heading_blocks"]:
        keys[page_of(i)]["source_schedule_heading_blocks"].append(i)
    for e in ov.get("source_text_units", []):
        keys[page_of(e["source_block_id"])]["source_text_units"].append(e)
    used = set()

    def locator(page: int) -> str:
        lines = sorted({ln.strip() for b in by_page[page] for ln in b["text"].split("\n") if len(ln.strip()) >= 12},
                       key=len, reverse=True)
        for ln in lines:
            if (sum(b["text"].count(ln) for b in by_page[page]) == 1
                    and sum(ln.casefold() in b["text"].casefold() for b in by_page[page]) == 1 and (page, ln) not in used):
                used.add((page, ln))
                return ln
        raise SystemExit(f"page {page}: no locator")

    out = []
    for p in sorted(keys):
        k = keys[p]
        loc = locator(p)
        path, sha = render(p)
        parts = []
        if k.get("source_reviewed_grid_rows"):
            labels = [s["label"] for s in k["source_reviewed_grid_rows"]]
            parts.append(f"Articles {labels[0]}–{labels[-1]} ({len(labels)} rows) as printed: each row's description, "
                         "period and starting point read line by line from the cells level with its number")
        if k.get("source_reviewed_containers"):
            parts.append("headings " + ", ".join(f"{e['kind']} {e['label']} ({e['heading']})"
                                                 for e in k["source_reviewed_containers"]))
        if k.get("source_schedule_heading_blocks"):
            parts.append("schedule heading(s) " + ", ".join(all_blocks[i]["text"].split("\n")[0].strip()
                                                           for i in k["source_schedule_heading_blocks"]))
        if k.get("source_apparatus_blocks") or k.get("source_reviewed_grid_apparatus"):
            parts.append(f"{len(k.get('source_apparatus_blocks', [])) + len(k.get('source_reviewed_grid_apparatus', []))}"
                         " set aside: the column header, rows of stars for omitted Articles, the omitted heading "
                         "'Part IV.– One year', or a page-foot note the footnote rule left inside a provision")
        if k.get("source_text_units"):
            parts.append("the note number '3.' after 'Indian Contract Act, 1872' in s.29(1) opens no section")
        r = {"document_id": DOC, "page_no": p, "match_text": loc, "before_text": loc, "after_text": loc,
             "render": path, "render_sha256": sha,
             "defect": "the First Schedule's Articles were read as clauses under the wrong Parts (Articles 5-31 under "
                       "Part III, not IV) and blocks setting several cells in one ran rows together (Article 16 "
                       "printed no period or starting point)",
             "fixes": "D-186 readings (reviewed_grid_rows kind article, read line by line; reviewed_table_container; "
                      "reviewed_schedule_heading; reviewed_apparatus_block): the page's own rows, headings and "
                      "set-asides, no law text changed",
             "observed": f"Page {p}: " + "; ".join(parts) + "."}
        if extra[p]:
            paths = [render(q) for q in sorted(extra[p])]
            r["additional_render"] = [x for x, _s in paths]
            r["additional_render_sha256"] = [s for _x, s in paths]
        for key, value in k.items():
            r[key] = value
        out.append(r)
    return out


def proto(extra: dict) -> None:
    """the tree the worker would build with these readings (nothing written)"""
    from nizam.storage import legal_write
    from nizam.workers.segment import build, reviewed_structural_overrides
    _d, sha, obs, source_id, title, year, _t, url = next(
        t for t in legal_write.documents_needing_segmentation(redo=True, include_review=True) if t[0] == DOC)
    blocks = legal_write.blocks_for(DOC)
    patches = legal_write.segmentation_patches_for(obs)
    res = legal_write.structural_resolutions_for(DOC)
    ov = reviewed_structural_overrides(res, patches) or {}
    for k, v in extra.items():
        ov[k] = list(ov.get(k) or []) + list(v)
    inst, _seg = build(DOC, sha, obs, source_id, title, year, url, blocks, legal_write.observed_on(obs), patches,
                       toc_dispositions=legal_write.toc_dispositions_for(obs), structural_resolutions=res,
                       structural_overrides=ov)
    out = ROOT / ".artifacts/limitation-schedule-punjab-2026-11-29/proto-tree.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    get = (lambda p, k: p.get(k)) if inst.provisions and isinstance(inst.provisions[0], dict) else getattr
    out.write_text("\n".join(f"{get(p, 'path')} | {get(p, 'kind')} {get(p, 'label')} | {get(p, 'heading') or ''} | "
                             f"{(get(p, 'text') or '')}" for p in inst.provisions), encoding="utf-8")
    kinds = defaultdict(int)
    for p in inst.provisions:
        kinds[get(p, "kind")] += 1
    print("provisions", len(inst.provisions), dict(kinds), "->", out)


def main() -> int:
    blocks = load_blocks()
    ov, rows, problems = overrides(blocks)
    live = [r for r in rows if not r["omitted"]]
    print(f"{len(rows)} openers ({len(live)} Articles, {len(rows) - len(live)} omitted); "
          f"apparatus {len(ov['source_apparatus_blocks'])}; problems {len(problems)}")
    for p in problems:
        print("  PROBLEM", p)
    if "--proto" in sys.argv:
        proto(ov)
    outs = [a for a in sys.argv[1:] if a.endswith(".json")]
    if outs:
        rs = readings(ov)
        Path(outs[0]).write_text(json.dumps(rs, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(rs)} readings -> {outs[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
