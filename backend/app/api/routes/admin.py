"""Admin routes — trigger indexing, scraping, model operations."""

from fastapi import APIRouter, Depends, BackgroundTasks, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db, get_current_user
from app.models.user import User

router = APIRouter()


def require_admin(current_user: User = Depends(get_current_user)):
    if not current_user.is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return current_user


@router.post("/index/statutes")
async def trigger_statute_indexing(
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Trigger BM25 + vector indexing for unindexed statutes."""
    from app.services.rag.indexer import index_unindexed_statutes
    background_tasks.add_task(index_unindexed_statutes, db)
    return {"message": "Statute indexing started in background"}


@router.post("/scrape/pakistan-code")
async def trigger_pakistan_code_scrape(
    background_tasks: BackgroundTasks,
    admin: User = Depends(require_admin),
):
    """Trigger scraping of Pakistan Code portal for new statutes."""
    from app.services.scraper.pakistan_code import scrape_pakistan_code
    background_tasks.add_task(scrape_pakistan_code)
    return {"message": "Pakistan Code scraping started in background"}


@router.post("/scrape/judgments")
async def trigger_judgment_scrape(
    background_tasks: BackgroundTasks,
    admin: User = Depends(require_admin),
):
    """Trigger scraping of Supreme Court judgment database."""
    from app.services.scraper.judgments import scrape_judgments
    background_tasks.add_task(scrape_judgments)
    return {"message": "Judgment scraping started in background"}


@router.get("/stats")
async def get_system_stats(db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin)):
    """Return system statistics."""
    from sqlalchemy import func, select
    from app.models.statute import Statute
    from app.models.judgment import Judgment

    statute_count = await db.execute(select(func.count()).select_from(Statute))
    judgment_count = await db.execute(select(func.count()).select_from(Judgment))

    return {
        "statutes": statute_count.scalar(),
        "judgments": judgment_count.scalar(),
    }
