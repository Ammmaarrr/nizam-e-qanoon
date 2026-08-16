"""
Supreme Court / High Court Judgment Scraper
============================================
Scrapes Pakistani court judgments from official judicial databases.
Extracts structured data: citation, court, facts, verdict, statutes cited.
"""

import asyncio
import json
import logging
import re
from pathlib import Path
from typing import Optional

import httpx
from bs4 import BeautifulSoup

from app.core.config import settings

logger = logging.getLogger(__name__)

JUDGMENT_SOURCES = [
    "https://www.supremecourt.gov.pk/judgments/",
    "https://www.ljcp.gov.pk/",
]

CITATION_PATTERN = re.compile(
    r"(?P<year>\d{4})\s+(?P<series>PLD|SCMR|YLR|MLD|CLC|PTD)\s+(?:(?P<court>[A-Z\s]+?)\s+)?(?P<page>\d+)",
    re.IGNORECASE,
)


def parse_citation(text: str) -> Optional[dict]:
    """Parse Pakistani legal citation format: '2022 PLD SC 123' or '2023 SCMR 456'."""
    match = CITATION_PATTERN.search(text)
    if match:
        return {
            "citation": match.group(0).strip(),
            "year": int(match.group("year")),
            "series": match.group("series").upper(),
            "court": (match.group("court") or "").strip(),
            "page": int(match.group("page")),
        }
    return None


def extract_judgment_sections(text: str) -> dict:
    """
    Extract structured sections from judgment text:
    - Facts
    - Arguments (both parties)
    - Legal reasoning
    - Verdict/Order
    """
    sections = {
        "facts": "",
        "arguments_plaintiff": "",
        "arguments_defendant": "",
        "legal_reasoning": "",
        "verdict": "",
    }

    # Simple heuristic section extraction
    fact_match = re.search(
        r"(?:Facts?|Background|Brief Facts?)[:\s]*(.+?)(?=(?:Arguments?|Submissions?|Held|Ratio|\Z))",
        text, re.IGNORECASE | re.DOTALL
    )
    if fact_match:
        sections["facts"] = fact_match.group(1).strip()[:2000]

    held_match = re.search(
        r"(?:Held|Order|Disposed|Allowed|Dismissed)[:\s]*(.+?)(?=\Z)",
        text, re.IGNORECASE | re.DOTALL
    )
    if held_match:
        sections["verdict"] = held_match.group(1).strip()[:2000]

    reasoning_match = re.search(
        r"(?:Reasoning|Ratio Decidendi|Legal Issue)[:\s]*(.+?)(?=(?:Held|Order|\Z))",
        text, re.IGNORECASE | re.DOTALL
    )
    if reasoning_match:
        sections["legal_reasoning"] = reasoning_match.group(1).strip()[:2000]

    return sections


async def scrape_judgments() -> None:
    """Main judgment scraping function."""
    output_dir = Path("data/judgments")
    output_dir.mkdir(parents=True, exist_ok=True)

    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; NizamEQanoon/1.0; Legal Research Bot)"
    }

    async with httpx.AsyncClient(headers=headers, follow_redirects=True) as client:
        for source_url in JUDGMENT_SOURCES:
            logger.info("Scraping judgments from: %s", source_url)
            try:
                response = await client.get(source_url, timeout=30)
                soup = BeautifulSoup(response.text, "html.parser")

                # Find judgment links
                links = soup.find_all("a", href=True)
                judgment_links = [
                    urljoin := __import__("urllib.parse", fromlist=["urljoin"]).urljoin
                    for link in links
                    if "judgment" in link.get("href", "").lower()
                    or "order" in link.get("href", "").lower()
                ]

            except Exception as exc:
                logger.error("Failed to scrape %s: %s", source_url, exc)

            await asyncio.sleep(settings.SCRAPE_DELAY_SECONDS)

    logger.info("Judgment scraping complete.")


async def load_sample_judgments(db) -> None:
    """Load sample judgment data for development/testing."""
    from app.db import crud

    sample_judgments = [
        {
            "citation": "PLD 2021 SC 1",
            "citation_series": "PLD",
            "court": "Supreme Court",
            "year": 2021,
            "case_title": "Federation of Pakistan v. Sample Respondent",
            "full_text": "Sample judgment text for development purposes.",
            "facts": "The petitioner challenged the constitutional validity of...",
            "verdict": "Petition dismissed.",
        },
        {
            "citation": "2020 SCMR 500",
            "citation_series": "SCMR",
            "court": "Supreme Court",
            "year": 2020,
            "case_title": "Sample v. Sample",
            "full_text": "Sample Supreme Court judgment.",
            "facts": "This case concerns property rights under Transfer of Property Act 1882.",
            "verdict": "Appeal allowed.",
        },
    ]

    for jdata in sample_judgments:
        existing = await crud.get_judgment_by_citation(db, jdata["citation"])
        if not existing:
            await crud.create_judgment(db, **jdata)
            logger.info("Created sample judgment: %s", jdata["citation"])
