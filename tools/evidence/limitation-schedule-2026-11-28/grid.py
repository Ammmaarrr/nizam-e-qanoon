"""grid.py -- the Limitation Act 1908's First Schedule (federal copy, doc 4237) as rows of whole source cells, read from
the blocks' positions (D-185). Read-only. Run directly for a page-by-page report of every Article's cells and every
block no row owns, which is what each page reading is checked against.

The page prints a three-column table: 'Description of suit' (x0 < 243), 'Period of limitation' (243 <= x0 < 368) and
'Time from which period begins to run' (x0 >= 368). A row's cells start at its Article's line: every cell of a row has
its top within the row's band, which runs from the Article's own top to the next Article's top on that page. A Part
heading is printed in the middle column BETWEEN rows, and its block's top is often inside the previous row's band, so
reading order put 'Part II.—Ninety days.' before Article 1's cells and shifted every last cell one row down."""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

DESC_MAX, TIME_MIN = 243.0, 368.0
FIRST_PAGE, LAST_PAGE = 14, 47
ANCHOR = re.compile(r"^\s*(\d{1,3}[A-Z]?)\s*\.?\s*[—–-]")
HEADER = re.compile(r"(?i)^\s*(?:THE FIRST SCHEDULE\.?\s*[—–-]\s*contd|(?:FIRST|SECOND|THIRD) DIVISION\s*:.*contd"
                    r"|Description of (?:suit|appeal|application)|run\.\s*$)")
PART = re.compile(r"^\s*(?:\d\[)?Part\s+([IVX]+)\s*\.?\s*[—–-]")
STARS = re.compile(r"^[\s*\d]*\*[\s*]*$")


def column(b: dict) -> int:
    return 0 if b["x0"] < DESC_MAX else (1 if b["x0"] < TIME_MIN else 2)


def load(path: str) -> list[dict]:
    return [b for b in json.loads(Path(path).read_text(encoding="utf-8")) if FIRST_PAGE <= b["page"] <= LAST_PAGE]


def rows_of(blocks: list[dict]) -> tuple[list[dict], list[dict]]:
    """(rows, unowned): each row {label, anchor, page, cells: [[ids],[ids],[ids]]}; unowned blocks on schedule pages"""
    by_page = defaultdict(list)
    for b in blocks:
        by_page[b["page"]].append(b)
    rows, owned = [], set()
    for p in sorted(by_page):
        pb = by_page[p]
        anchors = sorted((b for b in pb if column(b) == 0 and ANCHOR.match(b["text"])), key=lambda b: b["y0"])
        for k, a in enumerate(anchors):
            top = a["y0"] - 2
            bottom = anchors[k + 1]["y0"] - 2 if k + 1 < len(anchors) else 10_000
            cells = [[], [], []]
            for b in sorted(pb, key=lambda b: b["order"]):
                if b["id"] in owned or HEADER.match(b["text"]) or PART.match(b["text"]) or STARS.match(b["text"]):
                    continue
                if top <= b["y0"] < bottom and b["y0"] < b["height"] * 0.82:
                    cells[column(b)].append(b["id"])
            if cells[0][:1] != [a["id"]]:
                cells[0] = [a["id"]] + [i for i in cells[0] if i != a["id"]]
            owned.update(i for col in cells for i in col)
            rows.append(dict(label=ANCHOR.match(a["text"]).group(1), anchor=a["id"], page=p, y0=a["y0"], cells=cells))
    unowned = [b for b in blocks if b["id"] not in owned]
    return rows, unowned


def main() -> int:
    blocks = load(sys.argv[1])
    by_id = {b["id"]: b for b in blocks}
    rows, unowned = rows_of(blocks)
    labels = [r["label"] for r in rows]
    print(f"{len(rows)} rows; labels {labels[0]}..{labels[-1]}; lettered {[l for l in labels if l[-1].isalpha()]}")
    nums = [int(re.match(r"\d+", l).group()) for l in labels]
    gaps = [(a, b) for a, b in zip(nums, nums[1:]) if b not in (a, a + 1)]
    print("number gaps:", gaps)
    show = sys.argv[2] if len(sys.argv) > 2 else "rows"
    if show == "rows":
        for r in rows:
            parts = [" + ".join(by_id[i]["text"].replace("\n", " ").strip()[:70] for i in col) for col in r["cells"]]
            print(f"p{r['page']} Art.{r['label']} #{r['anchor']}\n   D: {parts[0]}\n   P: {parts[1]}\n   T: {parts[2]}")
    print("--- not owned by a row")
    for b in unowned:
        print(f"p{b['page']} #{b['id']} c{column(b)} y{b['y0']:.0f} | {b['text'].replace(chr(10), ' / ')[:100]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
