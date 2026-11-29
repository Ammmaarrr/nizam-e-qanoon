"""build_readings.py [--proto] [OUT.json] -- page readings that rebuild the First Schedule of the Limitation Act 1908,
federal copy (document 4237, observation 107, released), D-185. Read-only on the database.

What the pages print (renders: .artifacts/limitation-schedule-2026-11-28/renders, read page by page):
  * p14 'THE FIRST SCHEDULE' / '(See section 3)' / 'FIRST DIVISION : SUITS', then a three-column table: 'Description of
    suit.' (x0 < 243), 'Period of limitation.' (243 <= x0 < 368), 'Time from which period begins to run.' (x0 >= 368).
    The Second Division (Appeals, p39) and Third Division (Applications, p41) follow; only the First Division prints
    Parts (I 'Thirty days' to X 'Sixty years'). The Second and Third Schedules (p47) are repealed stubs.
  * Every cell of a row starts at its Article's line: the row's cells have their tops in the band from the Article's top
    to the next Article's top. A Part heading is printed in the middle column BETWEEN rows; reading order put it before
    the previous row's last cells, which is why every 'time from which' cell had moved one row down.
  * Every later page repeats 'THE FIRST SCHEDULE.—contd.', '<N> DIVISION : <...>—contd.', the column header (its last
    word 'run.' a block of its own) and the open Part ('Part IV.—One / year—contd.'): set aside (apparatus).
  * Several Articles share one description block where the rows are short ('58.—Like suit ... 259.—For money lent ...');
    each row starts at its printed line. A note number printed as a superscript is glued to some labels: '252.—' is
    note 2 on Article 52 ('2 See foot-note 1 under article 52'), '3[48A.—' the insertion of Article 48A.
  * Omitted Articles print as rows of stars ('2* * *', Article 4 omitted by Act 20 of 1937): set aside, the omission is
    the footnote's, which the corpus does not serve as law.
The rows: one reading per page (the page of the row's first block), `source_reviewed_grid_rows` kind `article`; the
headings: `source_reviewed_containers`; the schedule's heading: `source_schedule_heading_blocks`."""
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon")
from nizam.storage.db import connect  # noqa: E402

ROOT = Path("/mnt/e/Nizam_e_Qanoon")
DOC = 4237
REL = ".artifacts/limitation-schedule-2026-11-28/renders"
FIRST, LAST = 14, 47
DESC_MAX, TIME_MIN = 243.0, 368.0
SCHEDULE = 636177
END_BLOCK = 637001                     # 'THE SECOND SCHEDULE.—...' on p47: the First Schedule's table ends above it

ANCHOR = re.compile(r"^\s*(?:(\d{1,2})\[)?(\d{1,3}[A-Z]?)\s*\.?\s*[—–-]")
HEADER = re.compile(r"(?i)^\s*(?:THE FIRST SCHEDULE\.?\s*[—–-]\s*contd|(?:FIRST|SECOND|THIRD) DIVISION\s*:\s*\w+\s*[—–-]?\s*"
                    r"contd|(?:SECOND|THIRD) DIVISION\s*:\s*APPLICATIONS\s*/?\s*contd|Description of (?:suit|appeal|"
                    r"application)|run\.\s*$)")
STARS = re.compile(r"^[\s*\d]*\*[\s*]*$")
FOOT = re.compile(r"^\s*\d{1,2}\s*(?:Subs|Ins|Added|Omitted|Om\.|The |See |Article|Rep|Words|Original|Clause|Sic|Inserted)")
PAGE = re.compile(r"^\s*Page \d+ of \d+")

# Divisions and Parts as printed: (block, kind, label, heading, parent, apparatus)
CONTAINERS = [
    (636179, "division", "FIRST DIVISION", "SUITS", SCHEDULE, []),
    (636181, "part", "I", "Thirty days.", 636179, []),
    (636184, "part", "II", "Ninety days.", 636179, []),
    (636188, "part", "III", "Six months.", 636179, []),
    (636203, "part", "IV", "One year", 636179, ["1[", "]"]),
    (636342, "part", "V", "Two years.", 636179, ["run."]),
    (636357, "part", "VI", "Three years.", 636179, []),
    (636675, "part", "VII", "Six years.", 636179, []),
    (636691, "part", "VIII", "Twelve years.", 636179, []),
    (636813, "part", "IX", "Thirty years.", 636179, []),
    (636832, "part", "X", "Sixty years.", 636179, []),       # its heading's second line is block 636833 'years.'
    (636852, "division", "SECOND DIVISION", "APPEALS", SCHEDULE, []),
    (636889, "division", "THIRD DIVISION", "APPLICATIONS.", SCHEDULE, []),
]
CONTINUED = {636832: 636833}           # container block -> the block printing the rest of its heading
FRAGMENT = re.compile(r"(?i)^(?:run\.|Part\s+[IVX]+\.?\s*[—–-]?|(?:One|Two|Three|Six|Twelve|Thirty|Sixty)\s+Years?\.?\s*[—–-]"
                      r"\s*(?:contd\.?)?|contd\.?)$")


_FIRST_X: dict[int, float] = {}


# page-foot notes the segmenter's own footnote rule did not take, read into a provision's text (each read on its page):
# p13 s.32 '1The original sub-sections (2) and (3) were re-numbered ...'; p35 '1 Article 133 omitted ...' (in Article
# 134B); p39 '1 The original words "Any suit by or on behalf of the Secretary of State ..."' (in Article 150); p40
# '1 Article 150A which was inserted ... has been omitted' (in Article 155); p43 'the words "Lahore, Rangoon and
# Nagpur" were subs. by ...' (a note's wrapped line, in Article 165)
LEAKED_NOTES = [636175, 636768, 636856, 636877, 636928]


def column(b: dict) -> int:
    """the column of a block's first printed line (p28 #636566's box starts at x60, its words in the third column)"""
    x = _FIRST_X.get(b["id"], b["x0"])
    return 0 if x < DESC_MAX else (1 if x < TIME_MIN else 2)


def first_line_x(b: dict, lines: list) -> float:
    # the column header's wrapped last word 'run.' can open a row's block (p39 'run.' / '150.—Under the Code')
    first = next((ln.strip() for ln in b["text"].split("\n") if ln.strip() and ln.strip() != "run."), "")
    key = re.sub(r"\s+", "", first)[:12]
    hits = [x for y, x, t in lines if b["y0"] - 3 <= y <= b["y1"] + 3 and b["x0"] - 3 <= x <= b["x1"] + 3
            and re.sub(r"\s+", "", t).startswith(key)]
    return min(hits) if hits and key else b["x0"]


def load_blocks() -> list[dict]:
    with connect() as c, c.cursor() as cur:
        cur.execute("""SELECT t.id, t.page_no, t.reading_order, t.x0, t.y0, t.x1, t.y1, t.text, pg.height FROM text_block t
                         JOIN page pg ON pg.document_id=t.document_id AND pg.page_no=t.page_no
                        WHERE t.document_id=%s AND t.page_no BETWEEN %s AND %s ORDER BY t.reading_order""",
                    (DOC, FIRST, LAST))
        return [dict(id=i, page=p, order=o, x0=float(x0), y0=float(y0), x1=float(x1), y1=float(y1), text=t or "",
                     height=float(h)) for i, p, o, x0, y0, x1, y1, t, h in cur.fetchall()]


def classify(blocks: list[dict]):
    """(apparatus ids, table blocks by page) -- table blocks are the cells and anchors of the First Schedule's rows"""
    container_ids = {c[0] for c in CONTAINERS}
    end_order = next(b["order"] for b in blocks if b["id"] == END_BLOCK)
    start_order = next(b["order"] for b in blocks if b["id"] == SCHEDULE)
    apparatus, table = [], defaultdict(list)
    apparatus.extend(LEAKED_NOTES)
    for b in blocks:
        if (not (start_order < b["order"] < end_order) or b["id"] in container_ids or b["id"] == 636178
                or b["id"] in LEAKED_NOTES or b["id"] in CONTINUED.values()):
            continue
        t = b["text"]
        if FOOT.match(t) or PAGE.match(t):
            continue                                   # the segmenter's own footnote and furniture rules take these
        if all(ln.strip() == "run." or STARS.match(ln) for ln in t.split("\n") if ln.strip()):
            apparatus.append(b["id"])                   # p40 'run. / 1* * * * * * *' (Article 150A omitted)
            continue
        if all(FRAGMENT.match(ln.strip()) for ln in t.split("\n") if ln.strip()):
            apparatus.append(b["id"])                   # p39 'run. / Part X.— / Sixty Years—': the open Part repeated
            continue
        if HEADER.match(t) or STARS.match(t) or CONT.match(t):
            value = next((k for k, ln in enumerate(t.split("\n")) if VALUE.match(ln)), None)
            if value is None:
                apparatus.append(b["id"])
                continue
            # the open Part's 'years—contd.' and a row's period printed as one block (p31 #636634, p34 #636725): the
            # header is an apparatus piece, the period the row's piece
            lines = t.split("\n")
            b["mixed"] = ("\n".join(lines[:value]), "\n".join(lines[value:]))
        table[b["page"]].append(b)
    return apparatus, table


CONT = re.compile(r"(?i)^\s*(?:Part\s+[IVX]+\.?\s*[—–-]|years?\.?\s*[—–-]\s*contd|contd\.?\s*$|Twelve\s*\n\s*Years\s*[—–-]\s*"
                  r"contd|years-contd)")
VALUE = re.compile(r"^\s*(?:\d\[)?(?:One|Two|Three|Six|Twelve|Thirty|Sixty|Ninety)\s+(?:years?|months?|days?)")


_PDF = None


def line_tops(page: int) -> list[tuple[float, float, str]]:
    """(y0, x0, text) of every printed line on the page, from the PDF itself: a row inside a shared description block
    starts at its own line, whose top the block's box does not give"""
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


def rows_of(table: dict, blocks_by_id: dict) -> tuple[list[dict], list[str]]:
    """one row per printed Article: label, marker, first block, prefix, cells [[desc], [period], [time]].

    A description block belongs to the row printed above it. A period or time cell belongs to the row whose top is
    nearest its own top: on some pages the third column is set a line higher than its row (p24: 'When the period of
    credit expires.' at y432 is Article 53's, at y444, not Article 52's), so a band from one Article to the next would
    misplace it. Cells printed well above a page's first row continue the last row of the page before."""
    rows, problems = [], []
    prev_num = 0
    # an Article opens at a line's start or after the period filler '..' on the line of the row before (p31)
    opener_at = re.compile(r"(?:^|(?<=\.\.\s))(?:(\d{1,2})\[)?(\d{1,3}[A-Z]?)\s*\.\s*[—–-]", re.M)
    for p in sorted(table):
        pb = sorted(table[p], key=lambda b: b["order"])
        lines = line_tops(p)
        for b in pb:
            _FIRST_X[b["id"]] = first_line_x(b, lines)
        openers = []                                   # (top, block, prefix, label, marker, position)
        for b in pb:
            if column(b) != 0:
                continue
            for m in opener_at.finditer(b["text"]):
                marker, label = m.group(1) or "", m.group(2)
                num = int(re.match(r"\d+", label).group())
                if not marker and num not in range(prev_num, prev_num + 3) and len(label) >= 3 and \
                        int(re.match(r"\d+", label[1:]).group()) in range(prev_num, prev_num + 3):
                    marker, label = label[0], label[1:]          # a superscript note number glued to the label
                    num = int(re.match(r"\d+", label).group())
                elif m.group(1):
                    marker = m.group(1) + "["
                prev_num = num
                line_end = b["text"].find("\n", m.start())
                line = b["text"][m.start():line_end if line_end >= 0 else None]
                prefix = line.strip()[:40]
                top = b["y0"]
                if m.start() > 0 and b["text"][:m.start()].strip():
                    head = re.sub(r"\s+", "", line)[:8]
                    hits = [y for y, x, t in lines if x < DESC_MAX and head in re.sub(r"\s+", "", t) and b["y0"] - 2 <= y]
                    if not hits:
                        problems.append(f"p{p} block {b['id']}: no printed line for {line.strip()[:30]!r}")
                    else:
                        top = min(hits)
                    if not line[m.end() - m.start():].strip() and b["text"][m.start() - 1] != "\n":
                        # set after the row before on its line, with nothing after the dash ('.. 111.—'): the row's
                        # words, period and time start a line lower
                        below = sorted(y for y, x, t in lines if x < DESC_MAX and y > top + 4)
                        top = below[0] if below else top
                openers.append((top, b, prefix, label, marker, m.start()))
        openers.sort(key=lambda o: (o[0], o[1]["order"], o[5]))
        if not openers:
            # no Article opens here (p47): every cell continues the last row, each block's lines in their columns
            for b in pb:
                runs = column_runs(b, lines)
                if runs is None:
                    rows[-1]["cells"][column(b)].append(b["id"])
                    continue
                for col, text in runs:
                    if col < 0:
                        b["apparatus_piece"] = text
                    else:
                        rows[-1]["cells"][col].append({"block": b["id"], "text": text})
            continue
        page_rows = []
        for o in openers:
            row = dict(label=o[3], marker=o[4], block=o[1]["id"], prefix=o[2], page=p, top=o[0],
                       cells=[[o[1]["id"]], [], []])
            rows.append(row)
            page_rows.append(row)
        prev_page_row = rows[len(rows) - len(page_rows) - 1] if len(rows) > len(page_rows) else None
        first_top = openers[0][0]

        def owner_of(y: float, col: int):
            tol = 2 if col == 0 else 15        # a period or time cell may be set up to a line above its row (p24)
            above = [r for r in page_rows if r["top"] <= y + tol]
            if not above and (col == 0 or y < first_top - 20):
                return prev_page_row
            return above[-1] if above else page_rows[0]

        anchors = {o[1]["id"] for o in openers}
        for b in pb:
            col = column(b)
            if b["id"] in anchors:
                # text before the block's first opener ends the row printed above (p28 #636565: Article 86(b))
                first = min(o[5] for o in openers if o[1] is b)
                lead = b["text"][:first]
                if lead.strip() == "run.":
                    b["apparatus_piece"] = "run."        # the column header's last word, not law
                elif lead.strip():
                    owner = owner_of(b["y0"], 0)
                    owner["cells"][0].append({"block": b["id"], "text": lead.rstrip()})
                continue
            lead_line = next((ln.strip() for ln in b["text"].split("\n") if ln.strip()), "")
            if lead_line == "run." and b["text"].strip() != "run.":
                # the column header's last word above a row's continuing words (p42: Article 160's 'rejected in
                # consequence of ...'): an apparatus piece, the rest the row's
                at = b["text"].index("run.") + len("run.")
                b["apparatus_piece"] = b["text"][:at].strip()
                owner = owner_of(b["y0"], col)
                owner["cells"][col].append({"block": b["id"], "text": b["text"][at:].strip()})
                continue
            if "mixed" in b:
                head, value = b["mixed"]
                owner = owner_of(b["y0"] + 14 * head.count("\n") + 14, col)
                owner["cells"][col].append({"block": b["id"], "text": value.strip()})
                b["apparatus_piece"] = head.strip()
                continue
            # a period or time block holding two rows' cells: split at the printed line where the next row starts
            pieces = split_by_rows(b, col, lines, page_rows, owner_of) if col else None
            if pieces:
                for owner, text in pieces:
                    owner["cells"][col].append({"block": b["id"], "text": text})
                continue
            owner = owner_of(b["y0"], col)
            if owner is None:
                problems.append(f"p{p} block {b['id']}: no row for {b['text'][:30]!r}")
                continue
            owner["cells"][col].append(b["id"])
    order = lambda c: (blocks_by_id[c if type(c) is int else c["block"]]["order"],  # noqa: E731
                       0 if type(c) is int else blocks_by_id[c["block"]]["text"].index(c["text"]))
    for r in rows:
        cells = []
        for k, c in enumerate(r["cells"]):
            uniq = []
            for v in c:
                if v not in uniq:
                    uniq.append(v)
            cells.append(sorted(uniq, key=order))
        cells[0] = [r["block"]] + [v for v in cells[0] if v != r["block"]]
        # 29 Nov: a first block printed across the page ('24.—For compensation for libel. When the libel is published.',
        # its period a separate block between) gives its time-column words to the row's third cell, as a piece
        anchor = blocks_by_id[r["block"]]
        if not cells[2] and anchor["x1"] > TIME_MIN + 20:
            tail = own_tail(anchor)
            if tail:
                cells[2] = [{"block": r["block"], "text": tail}]
        r["cells"] = cells
        spans_time = any(blocks_by_id[v if type(v) is int else v["block"]]["x1"] > TIME_MIN + 20 for v in cells[1])
        if not cells[1] or not (cells[2] or spans_time):
            problems.append(f"p{r['page']} Article {r['label']}: {len(cells[1])} period, {len(cells[2])} time")
    return rows, problems


def own_tail(b: dict) -> str | None:
    """the words of block `b` printed in the time column (span x0 >= TIME_MIN - 10), when they are the block's last
    words; None otherwise (then the row is reported, not guessed)"""
    line_tops(b["page"])                                   # opens the PDF
    spans = []
    for blk in _PDF[b["page"] - 1].get_text("dict")["blocks"]:
        for ln in blk.get("lines", []):
            for s in ln["spans"]:
                x0, y0 = s["bbox"][0], s["bbox"][1]
                if (b["y0"] - 2 <= y0 <= b["y1"] + 2 and b["x0"] - 3 <= x0 <= b["x1"] + 3
                        and x0 >= TIME_MIN - 10 and s["text"].strip()):
                    spans.append((round(y0, 0), x0, s["text"]))
    words = " ".join(t.strip() for _y, _x, t in sorted(spans)).split()
    whole = b["text"].rstrip()
    # the block's own characters (its line break kept), matched word by word at its end
    m = re.search(r"\s(" + r"\s+".join(map(re.escape, words)) + r")$", whole) if words else None
    return m.group(1) if m else None


def _line_positions(b: dict, lines: list) -> list | None:
    """[(y, x) or None] for each of the block's text lines, matched in order to the PDF's printed lines"""
    pdf = sorted((round(y, 0), x, t) for y, x, t in lines
                 if b["y0"] - 2 <= y <= b["y1"] + 2 and b["x0"] - 3 <= x <= b["x1"] + 3)
    out, used = [], set()
    for ln in b["text"].split("\n"):
        if not ln.strip():
            out.append(None)
            continue
        key = re.sub(r"\s+", "", ln)[:10]
        k = next((i for i in range(len(pdf)) if i not in used and re.sub(r"\s+", "", pdf[i][2]).startswith(key)), None)
        if k is None:
            return None
        used.add(k)
        out.append((pdf[k][0], pdf[k][1]))
    return out


def _runs(text_lines: list, owners: list) -> list:
    for i, o in enumerate(owners):                     # blank lines go with the line before them
        if o is None:
            owners[i] = owners[i - 1] if i else next(x for x in owners if x is not None)
    out = []
    for i, ln in enumerate(text_lines):
        if out and out[-1][0] == owners[i] if not isinstance(owners[i], dict) else out and out[-1][0] is owners[i]:
            out[-1][1].append(ln)
        else:
            out.append((owners[i], [ln]))
    return [(o, "\n".join(ls).strip()) for o, ls in out if "\n".join(ls).strip()]


def column_runs(b: dict, lines: list) -> list | None:
    """[(column, piece)] when the block's lines lie in more than one column ('run.' is column -1, the header's);
    None when they lie in one"""
    pos = _line_positions(b, lines)
    if pos is None:
        return None
    text_lines = b["text"].split("\n")
    cols = [None if p is None else (-1 if text_lines[i].strip() == "run." else
                                    0 if p[1] < DESC_MAX else 1 if p[1] < TIME_MIN else 2) for i, p in enumerate(pos)]
    if len({c for c in cols if c is not None}) < 2:
        return None
    return _runs(text_lines, cols)


def split_by_rows(b: dict, col: int, lines: list, page_rows: list, owner_of) -> list | None:
    """[(row, piece)] when the block holds more than one row's cell; None when one row owns it. The block is cut at
    the printed line nearest each later row's top (p31: 'acceptance.' ends Article 111's cell, 14pt above Article 112;
    'When the call is payable.' is level with Article 112)"""
    pos = _line_positions(b, lines)
    if pos is None:
        return None
    text_lines = b["text"].split("\n")
    printed = [(i, p[0]) for i, p in enumerate(pos) if p is not None]
    first_owner = owner_of(printed[0][1], col)
    later = [r for r in page_rows if r["top"] > printed[0][1] + 8 and r["top"] <= printed[-1][1] + 8
             and page_rows.index(r) > page_rows.index(first_owner)]
    if not later:
        return None
    cuts = {}
    for r in later:
        i, _y = min(printed, key=lambda t: abs(t[1] - r["top"]))
        if i != printed[0][0]:
            cuts[i] = r
    if not cuts:
        return None
    owners, cur = [], first_owner
    for i in range(len(text_lines)):
        cur = cuts.get(i, cur)
        owners.append(cur if pos[i] is not None else None)
    out = []
    for i, ln in enumerate(text_lines):
        o = owners[i] or (out[-1][0] if out else first_owner)
        if out and out[-1][0] is o:
            out[-1][1].append(ln)
        else:
            out.append((o, [ln]))
    return [(o, "\n".join(ls).strip()) for o, ls in out if "\n".join(ls).strip()]


def parent_of(row: dict, blocks_by_id: dict) -> int:
    """the Part (First Division) or Division the row sits under: the last container printed before its first block"""
    order = blocks_by_id[row["block"]]["order"]
    if row["label"] in ("1",):
        return 636181
    before = [c for c in CONTAINERS if blocks_by_id[c[0]]["order"] < order]
    # a Part heading printed between rows sits in the previous row's band: a row belongs to the Part whose heading is
    # printed ABOVE the row's own top (same page) or on an earlier page
    rb = blocks_by_id[row["block"]]
    above = [c for c in CONTAINERS if (blocks_by_id[c[0]]["page"], blocks_by_id[c[0]]["y0"]) < (rb["page"], rb["y0"])]
    last = above[-1] if above else before[-1]
    if last[1] == "division" and last[2] == "FIRST DIVISION":
        raise SystemExit(f"Article {row['label']} has no Part")
    return last[0]


def overrides(blocks: list[dict]) -> tuple[dict, list[dict], list[str]]:
    by_id = {b["id"]: b for b in blocks}
    apparatus, table = classify(blocks)
    rows, problems = rows_of(table, by_id)
    specs = []
    for r in rows:
        # a period block printing the time too (p44 '2[Thirty days] .. The date of the dismissal.') leaves the time
        # column empty: an empty column is left out, the row's text is its cells in printed order
        s = dict(source_block_id=r["block"], source_prefix=r["prefix"], label=r["label"], kind="article",
                 parent_block_id=parent_of(r, by_id), cells=[c for c in r["cells"] if c])
        if r["marker"]:
            s["marker"] = r["marker"]
        specs.append(s)
    conts = [dict(source_block_id=c[0], kind=c[1], label=c[2], heading=c[3], parent_block_id=c[4], apparatus=c[5],
                  **({"continued_block_id": CONTINUED[c[0]]} if c[0] in CONTINUED else {}))
             for c in CONTAINERS]
    grid_apparatus = [{"block": b["id"], "text": b["apparatus_piece"]} for b in blocks if b.get("apparatus_piece")]
    # the Second and Third Schedules (p47, repealed stubs) are the Act's own schedules beside the First
    ov = {"source_schedule_heading_blocks": [SCHEDULE, 637001, 637003], "source_reviewed_containers": conts,
          "source_apparatus_blocks": apparatus, "source_reviewed_grid_rows": specs}
    if grid_apparatus:
        ov["source_reviewed_grid_apparatus"] = grid_apparatus
    return ov, rows, problems


def render(page: int) -> tuple[str, str]:
    path = f"{REL}/doc{DOC}-p{page}.png"
    if not (ROOT / path).exists():
        line_tops(page)                                # opens the PDF
        _PDF[page - 1].get_pixmap(dpi=120).save(ROOT / path)
    return path, hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def readings(ov: dict) -> list[dict]:
    """one reading per page: every structural entry whose block (a row's: its first block) is printed there"""
    with connect() as c, c.cursor() as cur:
        cur.execute("SELECT id, page_no, text FROM text_block WHERE document_id=%s AND page_no BETWEEN %s AND %s",
                    (DOC, FIRST - 1, LAST))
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
                         "period and starting point read from the cells level with its number")
        if k.get("source_reviewed_containers"):
            parts.append("headings " + ", ".join(f"{e['kind']} {e['label']} ({e['heading']})"
                                                 for e in k["source_reviewed_containers"]))
        if k.get("source_schedule_heading_blocks"):
            parts.append("schedule heading(s) " + ", ".join(all_blocks[i]["text"].split("\n")[0].strip()
                                                           for i in k["source_schedule_heading_blocks"]))
        if k.get("source_apparatus_blocks"):
            parts.append(f"{len(k['source_apparatus_blocks'])} block(s) set aside: the repeated schedule/division/"
                         "column header, the open Part repeated, rows of stars for omitted entries, or a page-foot "
                         "note the footnote rule missed")
        r = {"document_id": DOC, "page_no": p, "match_text": loc, "before_text": loc, "after_text": loc,
             "render": path, "render_sha256": sha,
             "defect": "the First Schedule's table was read as body text: its heading opened nothing, Part headings "
                       "printed between rows were read before the previous row's last cells (each starting point "
                       "moved one row down), and repeated headers and page-foot notes ran into the Articles",
             "fixes": "D-185 readings (reviewed_grid_rows kind article, reviewed_table_container, reviewed_schedule_"
                      "heading, reviewed_apparatus_block): the page's own rows, headings and apparatus, no law text "
                      "changed",
             "observed": f"Page {p}: " + "; ".join(parts) + "."}
        if extra[p]:
            paths = [render(q) for q in sorted(extra[p])]
            r["additional_render"] = [x for x, _s in paths]
            r["additional_render_sha256"] = [s for _x, s in paths]
        for key, value in k.items():
            r[key] = value
        out.append(r)
    return out


def main() -> int:
    blocks = load_blocks()
    ov, rows, problems = overrides(blocks)
    print(f"{len(rows)} rows; apparatus {len(ov['source_apparatus_blocks'])}; problems {len(problems)}")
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


def proto(extra: dict) -> None:
    """the tree the worker would build with these readings added (nothing written)"""
    from nizam.storage import legal_write
    from nizam.workers.segment import build, reviewed_structural_overrides
    # the worker's own target tuple for this document (doc, sha, observation, source, title, year, type, url)
    _d, sha, obs, source_id, title, year, _t, url = next(
        t for t in legal_write.documents_needing_segmentation(redo=True, include_review=True) if t[0] == DOC)
    blocks = legal_write.blocks_for(DOC)
    patches = legal_write.segmentation_patches_for(obs)
    res = legal_write.structural_resolutions_for(DOC)
    ov = reviewed_structural_overrides(res, patches) or {}
    for k, v in extra.items():
        # once recorded, the readings under test REPLACE the recorded ones (they are a full set, never a delta)
        ov[k] = list(v)
    inst, seg = build(DOC, sha, obs, source_id, title, year, url, blocks, legal_write.observed_on(obs), patches,
                      toc_dispositions=legal_write.toc_dispositions_for(obs), structural_resolutions=res,
                      structural_overrides=ov)
    out = ROOT / ".artifacts/limitation-schedule-2026-11-28/proto-tree.txt"
    lines = []
    get = (lambda p, k: p.get(k)) if inst.provisions and isinstance(inst.provisions[0], dict) else getattr
    for p in inst.provisions:
        lines.append(f"{get(p, 'path')} | {get(p, 'kind')} {get(p, 'label')} | {get(p, 'heading') or ''} | "
                     f"{(get(p, 'text') or '')}")
    out.write_text("\n".join(lines), encoding="utf-8")
    kinds = defaultdict(int)
    for p in inst.provisions:
        kinds[get(p, "kind")] += 1
    print("provisions", len(inst.provisions), dict(kinds), "->", out)


if __name__ == "__main__":
    raise SystemExit(main())
