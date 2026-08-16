"""
Indexing pipeline — pulls unindexed statutes/judgments from PostgreSQL,
builds BM25 index and upserts Qdrant vector embeddings.
"""

import logging
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import crud
from app.services.rag.bm25_search import get_bm25
from app.services.rag.vector_search import get_vector_engine

logger = logging.getLogger(__name__)


async def index_unindexed_statutes(db: AsyncSession) -> None:
    """Build/update BM25 and vector index for all un-indexed statutes."""
    statutes = await crud.get_statutes_not_indexed(db, limit=500)
    if not statutes:
        logger.info("No unindexed statutes found.")
        return

    logger.info("Indexing %d statutes...", len(statutes))
    vector_engine = get_vector_engine()

    for statute in statutes:
        try:
            vector_engine.index_document(
                doc_id=statute.id,
                text=f"{statute.title}\n\n{statute.full_text}",
                title=statute.title,
                source_type="statute",
                category=statute.category,
            )
            await crud.mark_statute_indexed(db, statute.id)
        except Exception as exc:
            logger.error("Failed to index statute id=%d: %s", statute.id, exc)

    # Rebuild BM25 index with ALL statutes (BM25 must be rebuilt from scratch)
    await _rebuild_bm25_index(db)
    logger.info("Indexing complete.")


async def _rebuild_bm25_index(db: AsyncSession) -> None:
    """Rebuild the full BM25 index from all active statutes."""
    statutes = await crud.get_statutes(db, skip=0, limit=10000)
    documents = [
        {
            "id": s.id,
            "source_type": "statute",
            "title": s.title,
            "text": f"{s.title}\n\n{s.full_text}",
            "category": s.category,
            "citation": "",
        }
        for s in statutes
    ]
    bm25 = get_bm25()
    bm25.build_index(documents)
    logger.info("BM25 index rebuilt with %d statutes.", len(documents))
