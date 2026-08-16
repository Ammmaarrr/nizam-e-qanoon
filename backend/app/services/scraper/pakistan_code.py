"""
Pakistan Code Scraper
=====================
Scrapes Pakistani statutes from pakistancode.gov.pk
The Pakistan Code portal contains 900+ federal statutes in digital form.

Run:
    python -m app.services.scraper.pakistan_code
Or via admin API endpoint: POST /api/v1/admin/scrape/pakistan-code

Implementation notes:
- Uses requests (sync) instead of httpx async to avoid Windows asyncio DNS issues
- Statute list page: /english/LGu0xAD.php (alphabetical)
- Statute hrefs start with "UY2F" (obfuscated PHP routing)
- Content is in a <div class="tab-content"> or largest <div> on detail pages
"""

import asyncio
import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import List, Optional
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

BASE_URL = "https://www.pakistancode.gov.pk"
LIST_URL = f"{BASE_URL}/english/LGu0xAD.php"
# Paginated by letter: /english/LGu0xAD?alp=A&page=1&action=inactive
LETTER_URL = f"{BASE_URL}/english/LGu0xAD?alp={{letter}}&page={{page}}&action=inactive"
LETTERS = list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
}

CATEGORY_MAP = {
    "criminal": "Criminal",
    "penal": "Criminal",
    "procedure": "Civil",
    "civil": "Civil",
    "family": "Family",
    "marriage": "Family",
    "divorce": "Family",
    "nikah": "Family",
    "labour": "Labour",
    "industrial": "Labour",
    "workmen": "Labour",
    "tax": "Tax",
    "income": "Tax",
    "customs": "Tax",
    "property": "Property",
    "transfer": "Property",
    "registration": "Property",
    "land": "Property",
    "constitutional": "Constitutional",
    "constitution": "Constitutional",
    "commercial": "Commercial",
    "companies": "Commercial",
    "banking": "Commercial",
    "environmental": "Environmental",
    "pollution": "Environmental",
    "evidence": "Criminal",
    "prevention": "Criminal",
    "corruption": "Criminal",
    "narcotics": "Criminal",
}


def _infer_category(title: str) -> str:
    title_lower = title.lower()
    for keyword, category in CATEGORY_MAP.items():
        if keyword in title_lower:
            return category
    return "General"


def _fetch_statutes_from_page(url: str) -> List[dict]:
    """Extract statute links from a single list page."""
    statutes = []
    try:
        r = requests.get(url, headers=HEADERS, timeout=30)
        r.raise_for_status()
        r.encoding = "utf-8"
        soup = BeautifulSoup(r.text, "html.parser")
        for link in soup.find_all("a", href=True):
            href = link["href"]
            text = link.get_text(strip=True)
            # Statute detail links start with "UY2F" (site-specific obfuscated routing)
            if href.startswith("UY2F") and text and len(text) > 5:
                full_url = urljoin(BASE_URL + "/english/", href)
                statutes.append({
                    "title": text,
                    "url": full_url,
                    "category": _infer_category(text),
                })
    except Exception as exc:
        logger.error("Failed to fetch page %s: %s", url, exc)
    return statutes


def _scrape_statute_list() -> List[dict]:
    """Fetch the complete statute list by iterating all letters A-Z with pagination."""
    all_statutes = []
    seen_urls: set = set()

    for letter in LETTERS:
        page = 1
        while True:
            url = LETTER_URL.format(letter=letter, page=page)
            results = _fetch_statutes_from_page(url)
            if not results:
                break  # no more pages for this letter
            new = [s for s in results if s["url"] not in seen_urls]
            if not new:
                break  # duplicate page — stop
            for s in new:
                seen_urls.add(s["url"])
            all_statutes.extend(new)
            logger.info("Letter %s page %d: +%d statutes (total %d)", letter, page, len(new), len(all_statutes))
            time.sleep(1.0)  # polite between pages
            page += 1

    logger.info("Found %d total statutes on Pakistan Code portal.", len(all_statutes))
    return all_statutes


def _scrape_statute_text(url: str) -> Optional[str]:
    """Fetch the full text of a single statute page."""
    try:
        r = requests.get(url, headers=HEADERS, timeout=30)
        r.raise_for_status()
        r.encoding = "utf-8"
        soup = BeautifulSoup(r.text, "html.parser")

        # Remove nav/header/footer noise
        for tag in soup.find_all(["nav", "header", "footer", "script", "style"]):
            tag.decompose()

        # Try known content containers in order of specificity
        for selector in [".tab-content", "#content", ".statute-text", "main", "article", ".entry-content"]:
            container = soup.select_one(selector)
            if container:
                text = container.get_text(separator="\n", strip=True)
                if len(text) > 200:
                    return text

        # Fallback: pick the largest <div> by text length
        divs = soup.find_all("div")
        if divs:
            best = max(divs, key=lambda d: len(d.get_text(strip=True)))
            text = best.get_text(separator="\n", strip=True)
            if len(text) > 200:
                return text

    except Exception as exc:
        logger.error("Failed to scrape %s: %s", url, exc)

    return None


def scrape_pakistan_code_sync(delay: float = 2.0) -> int:
    """
    Synchronous scraper — fetches all statutes and saves to data/statutes/*.json.
    Returns number of statutes saved.
    """
    output_dir = Path("data/statutes")
    output_dir.mkdir(parents=True, exist_ok=True)

    statute_list = _scrape_statute_list()
    saved = 0

    for i, meta in enumerate(statute_list):
        title = meta["title"]
        logger.info("[%d/%d] %s", i + 1, len(statute_list), title)

        # Skip if already saved
        safe = "".join(c if c.isalnum() or c in " _-" else "_" for c in title)[:100]
        out_path = output_dir / f"{safe}.json"
        if out_path.exists():
            logger.debug("Already saved, skipping: %s", safe)
            saved += 1
            continue

        text = _scrape_statute_text(meta["url"])
        if text and len(text) > 200:
            data = {
                "title": title,
                "category": meta["category"],
                "source_url": meta["url"],
                "full_text": text,
            }
            out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            saved += 1
            logger.info("Saved: %s (%d chars)", safe, len(text))
        else:
            logger.warning("No content for: %s", title)

        time.sleep(delay)

    logger.info("Pakistan Code scraping complete. Saved %d / %d statutes.", saved, len(statute_list))
    return saved


async def scrape_pakistan_code() -> None:
    """Async wrapper — runs the sync scraper in a thread pool to avoid blocking the event loop."""
    loop = asyncio.get_event_loop()
    with ThreadPoolExecutor(max_workers=1) as pool:
        await loop.run_in_executor(pool, scrape_pakistan_code_sync, 2.0)


async def load_scraped_statutes_to_db(db) -> None:
    """Load saved statute JSON files into PostgreSQL. Skips duplicates by source_url."""
    from sqlalchemy import select
    from app.models.statute import Statute
    from app.db import crud

    statute_dir = Path("data/statutes")
    if not statute_dir.exists():
        logger.warning("No statute directory at %s", statute_dir)
        return

    files = list(statute_dir.glob("*.json"))
    logger.info("Loading %d statute files into database...", len(files))

    for file_path in files:
        try:
            data = json.loads(file_path.read_text(encoding="utf-8"))
            existing = (await db.execute(
                select(Statute).where(Statute.source_url == data.get("source_url"))
            )).scalar_one_or_none()

            if existing:
                continue

            await crud.create_statute(
                db,
                title=data["title"],
                full_text=data["full_text"],
                category=data.get("category", "General"),
                source_url=data.get("source_url"),
                language="en",
            )
        except Exception as exc:
            logger.error("Failed to load %s: %s", file_path.name, exc)

    logger.info("Statute loading complete.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    scrape_pakistan_code_sync(delay=2.0)
