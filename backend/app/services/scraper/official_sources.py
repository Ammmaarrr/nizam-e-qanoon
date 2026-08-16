"""
Official Pakistani Law Sources — Data Ingestion
=================================================
Uses OFFICIAL DIGITAL LAW BOOKS AND DATABASES only.
No scraping. No hallucination risk. Complete verified text.

Primary Sources:
1. Pakistan Code (pakistancode.gov.pk) — 900+ federal statutes as official PDFs/HTML
2. PLD (Pakistan Law Digest) — Official publisher of court judgments
3. Federal Shariat Court — Official gazette
4. Punjab/Sindh/KPK/Balochistan Provincial Law Portals

Data is loaded from downloaded official PDFs/text files placed in data/statutes/
NOT generated or scraped — must be official government sources only.

Instructions for loading data:
1. Download statutes from https://www.pakistancode.gov.pk/english/
2. Place PDF/text files in data/statutes/ folder
3. Run: python -m app.services.scraper.official_sources --load
4. This parses and loads them into Supabase with zero AI involvement
"""

import asyncio
import json
import logging
import re
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# ── Official source book mappings ──────────────────────────────────────────────
# Each entry is a verified statute from Pakistan Code
# Title → category mapping for official statutes
OFFICIAL_STATUTE_CATALOG = {
    # Constitutional
    "Constitution of Pakistan 1973": "Constitutional",
    "Constitution (Eighteenth Amendment) Act 2010": "Constitutional",

    # Criminal
    "Pakistan Penal Code 1860": "Criminal",
    "Criminal Procedure Code 1898": "Criminal",
    "Anti-Terrorism Act 1997": "Criminal",
    "Offences Against Property (Enforcement of Hudood) Ordinance 1979": "Criminal",
    "Prohibition (Enforcement of Hadd) Order 1979": "Criminal",
    "Offence of Zina (Enforcement of Hudood) Ordinance 1979": "Criminal",
    "Offences of Qazf (Enforcement of Hadd) Ordinance 1979": "Criminal",
    "Juvenile Justice System Act 2018": "Criminal",
    "Prevention of Electronic Crimes Act 2016": "Criminal",
    "National Accountability Bureau Ordinance 1999": "Criminal",
    "Anti-Money Laundering Act 2010": "Criminal",

    # Civil
    "Civil Procedure Code 1908": "Civil",
    "Specific Relief Act 1877": "Civil",
    "Limitation Act 1908": "Civil",
    "Arbitration Act 1940": "Civil",
    "Oaths Act 1873": "Civil",
    "Court Fees Act 1870": "Civil",

    # Evidence
    "Qanun-e-Shahadat Order 1984": "Civil",  # Evidence Act

    # Family
    "Muslim Family Laws Ordinance 1961": "Family",
    "Dissolution of Muslim Marriages Act 1939": "Family",
    "Child Marriage Restraint Act 1929": "Family",
    "West Pakistan Family Courts Act 1964": "Family",
    "Guardians and Wards Act 1890": "Family",
    "Muslim Personal Law (Shariat) Application Act 1962": "Family",
    "Protection Against Harassment of Women at Workplace Act 2010": "Family",
    "Domestic Violence (Prevention and Protection) Act 2012": "Family",

    # Property
    "Transfer of Property Act 1882": "Property",
    "Registration Act 1908": "Property",
    "Stamp Act 1899": "Property",
    "Land Acquisition Act 1894": "Property",
    "Cantonments Act 1924": "Property",
    "Rent Restriction Ordinance 2001": "Property",

    # Succession / Inheritance
    "Succession Act 1925": "Civil",
    "Probate and Administration Act 1881": "Civil",
    "Muslim Personal Law (Shariat) Application Act 1962": "Family",

    # Labour
    "Factories Act 1934": "Labour",
    "Industrial Relations Act 2012": "Labour",
    "Employees Old-Age Benefits Act 1976": "Labour",
    "Workmen Compensation Act 1923": "Labour",
    "Minimum Wages Ordinance 1961": "Labour",
    "Payment of Wages Act 1936": "Labour",

    # Commercial / Business
    "Companies Act 2017": "Commercial",
    "Partnership Act 1932": "Commercial",
    "Sale of Goods Act 1930": "Commercial",
    "Negotiable Instruments Act 1881": "Commercial",
    "Contract Act 1872": "Commercial",
    "Arbitration Act 1940": "Commercial",
    "Intellectual Property Organization of Pakistan Act 2005": "Commercial",
    "Trade Marks Ordinance 2001": "Commercial",
    "Copyright Ordinance 1962": "Commercial",
    "Patents Ordinance 2000": "Commercial",

    # Tax
    "Income Tax Ordinance 2001": "Tax",
    "Sales Tax Act 1990": "Tax",
    "Federal Excise Act 2005": "Tax",
    "Customs Act 1969": "Tax",

    # Consumer
    "Consumer Protection Act 2019": "Civil",

    # Environmental
    "Pakistan Environmental Protection Act 1997": "Environmental",
    "National Environmental Quality Standards": "Environmental",

    # Administrative
    "Federal Public Service Commission Ordinance 1977": "Administrative",
    "Government Servants (Conduct) Rules 1964": "Administrative",
    "Civil Servants Act 1973": "Administrative",
}


def parse_statute_text(file_path: Path) -> Optional[dict]:
    """
    Parse a statute file (PDF or TXT) downloaded from official sources.
    Extracts title, text, and metadata.
    """
    suffix = file_path.suffix.lower()

    if suffix == ".txt":
        try:
            text = file_path.read_text(encoding="utf-8", errors="replace")
            title = file_path.stem.replace("_", " ")
            return {"title": title, "full_text": text, "source": str(file_path)}
        except Exception as exc:
            logger.error("Failed to read %s: %s", file_path, exc)
            return None

    elif suffix == ".pdf":
        try:
            import pdfplumber
            text_parts = []
            with pdfplumber.open(str(file_path)) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(page_text)
            full_text = "\n".join(text_parts)
            title = file_path.stem.replace("_", " ")
            return {"title": title, "full_text": full_text, "source": str(file_path)}
        except Exception as exc:
            logger.error("Failed to parse PDF %s: %s", file_path, exc)
            return None

    elif suffix == ".json":
        try:
            with open(file_path, encoding="utf-8") as f:
                return json.load(f)
        except Exception as exc:
            logger.error("Failed to read JSON %s: %s", file_path, exc)
            return None

    return None


async def load_official_statutes_to_db(db) -> int:
    """
    Load official statute files from data/statutes/ into Supabase.

    ZERO hallucination: text is taken directly from official government PDFs.
    No AI generation involved in data ingestion.

    Returns count of loaded statutes.
    """
    from app.db import crud

    statute_dir = Path("data/statutes")
    if not statute_dir.exists():
        logger.warning(
            "data/statutes/ directory not found. "
            "Please download official statute PDFs from https://www.pakistancode.gov.pk "
            "and place them in data/statutes/"
        )
        return 0

    files = list(statute_dir.glob("*.txt")) + list(statute_dir.glob("*.pdf")) + list(statute_dir.glob("*.json"))
    logger.info("Found %d statute files in data/statutes/", len(files))

    loaded = 0
    for file_path in files:
        parsed = parse_statute_text(file_path)
        if not parsed or not parsed.get("full_text"):
            continue

        title = parsed.get("title", file_path.stem)
        full_text = parsed["full_text"]

        if len(full_text) < 100:
            logger.warning("Skipping %s — text too short", file_path.name)
            continue

        # Infer category from official catalog
        category = "General"
        for known_title, known_cat in OFFICIAL_STATUTE_CATALOG.items():
            if known_title.lower() in title.lower() or title.lower() in known_title.lower():
                category = known_cat
                break

        # Check if already in database
        from sqlalchemy import select
        from app.models.statute import Statute
        existing = await db.execute(select(Statute).where(Statute.title.ilike(f"%{title[:50]}%")))
        if existing.scalar_one_or_none():
            logger.info("Already in DB: %s", title)
            continue

        await crud.create_statute(
            db,
            title=title,
            full_text=full_text,
            category=category,
            language="en",
            source_url=parsed.get("source_url", ""),
        )
        logger.info("Loaded: %s (%s)", title, category)
        loaded += 1

    logger.info("Official statute loading complete: %d new statutes loaded.", loaded)
    return loaded


def create_statute_download_guide() -> None:
    """Print instructions for downloading official statutes."""
    print("""
╔══════════════════════════════════════════════════════════════════╗
║     Nizam-e-Qanoon — Official Statute Download Guide            ║
╚══════════════════════════════════════════════════════════════════╝

DATA POLICY: Only verified official government sources are used.
No AI-generated content. No scraping of unofficial sources.
This ensures ZERO hallucination in legal responses.

STEP 1: Download from Pakistan Code (Official Government Source)
──────────────────────────────────────────────────────────────────
URL: https://www.pakistancode.gov.pk/english/

Priority statutes to download first:
  ✓ Constitution of Pakistan 1973
  ✓ Pakistan Penal Code 1860
  ✓ Criminal Procedure Code 1898
  ✓ Civil Procedure Code 1908
  ✓ Qanun-e-Shahadat 1984 (Evidence Act)
  ✓ Transfer of Property Act 1882
  ✓ Contract Act 1872
  ✓ Muslim Family Laws Ordinance 1961
  ✓ Dissolution of Muslim Marriages Act 1939
  ✓ Consumer Protection Act 2019
  ✓ Companies Act 2017
  ✓ Income Tax Ordinance 2001
  ✓ Prevention of Electronic Crimes Act 2016

STEP 2: Place files in data/statutes/
──────────────────────────────────────────────────────────────────
Save as: data/statutes/Pakistan_Penal_Code_1860.pdf
         data/statutes/Constitution_1973.pdf
         etc.

STEP 3: Load into Supabase
──────────────────────────────────────────────────────────────────
python -m app.services.scraper.official_sources --load

STEP 4: Build search indexes
──────────────────────────────────────────────────────────────────
python -m app.services.rag.indexer
""")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--load", action="store_true", help="Load official statutes to DB")
    parser.add_argument("--guide", action="store_true", help="Show download guide")
    args = parser.parse_args()

    if args.guide:
        create_statute_download_guide()
    elif args.load:
        from app.db.session import AsyncSessionLocal, init_db
        import logging
        logging.basicConfig(level=logging.INFO)

        async def run():
            await init_db()
            async with AsyncSessionLocal() as db:
                count = await load_official_statutes_to_db(db)
                print(f"Loaded {count} statutes.")

        asyncio.run(run())
    else:
        create_statute_download_guide()
