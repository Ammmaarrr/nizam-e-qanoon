"""
Upload scraped statute JSON files to Supabase as they appear.
Run alongside the scraper: python upload_statutes.py

Polls data/statutes/ every 30s, uploads any new files, then exits
when the scraper finishes (no new files for 3 consecutive polls).
"""
import asyncio
import json
import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, ".")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

STATUTE_DIR = Path("data/statutes")
UPLOADED_LOG = Path("data/statutes/.uploaded.txt")
POLL_INTERVAL = 30  # seconds
IDLE_ROUNDS_TO_EXIT = 3  # exit after 3 polls with no new files


async def main():
    from app.db.session import AsyncSessionLocal
    from app.db import crud
    from sqlalchemy import select
    from app.models.statute import Statute

    # Load already-uploaded set
    uploaded: set = set()
    if UPLOADED_LOG.exists():
        uploaded = set(UPLOADED_LOG.read_text(encoding="utf-8").splitlines())

    idle_rounds = 0
    total_uploaded = 0

    logger.info("Starting uploader — polling every %ds", POLL_INTERVAL)

    while True:
        files = list(STATUTE_DIR.glob("*.json"))
        new_files = [f for f in files if f.name not in uploaded]

        if not new_files:
            idle_rounds += 1
            logger.info("No new files (%d/%d idle rounds)", idle_rounds, IDLE_ROUNDS_TO_EXIT)
            if idle_rounds >= IDLE_ROUNDS_TO_EXIT:
                logger.info("No new files for %d rounds — upload complete. Total: %d", IDLE_ROUNDS_TO_EXIT, total_uploaded)
                break
            await asyncio.sleep(POLL_INTERVAL)
            continue

        idle_rounds = 0
        logger.info("Found %d new statute files to upload", len(new_files))

        for file_path in new_files:
            # Fresh session per statute — a dropped connection can't cascade failures
            try:
                data = json.loads(file_path.read_text(encoding="utf-8"))
                async with AsyncSessionLocal() as db:
                    existing = (await db.execute(
                        select(Statute).where(Statute.source_url == data.get("source_url"))
                    )).scalar_one_or_none()

                    if not existing:
                        await crud.create_statute(
                            db,
                            title=data["title"],
                            full_text=data["full_text"],
                            category=data.get("category", "General"),
                            source_url=data.get("source_url"),
                            language="en",
                        )
                        await db.commit()
                        total_uploaded += 1
                        logger.info("Uploaded [%d]: %s", total_uploaded, data["title"][:70])
                    else:
                        logger.debug("Already in DB: %s", file_path.name)

                uploaded.add(file_path.name)

            except Exception as exc:
                logger.error("Failed %s: %s", file_path.name, exc)

        # Persist uploaded log
        UPLOADED_LOG.write_text("\n".join(uploaded), encoding="utf-8")
        logger.info("Batch done. Sleeping %ds...", POLL_INTERVAL)
        await asyncio.sleep(POLL_INTERVAL)

    logger.info("All statutes uploaded to Supabase.")


if __name__ == "__main__":
    asyncio.run(main())
