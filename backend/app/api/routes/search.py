"""Hybrid legal search endpoint (BM25 + Semantic + Cross-Encoder reranking)."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db, get_anonymous_mode
from app.schemas.search import SearchRequest, SearchResponse
from app.services.rag.hybrid_search import HybridSearchEngine

router = APIRouter()
_search_engine: HybridSearchEngine | None = None


def get_search_engine() -> HybridSearchEngine:
    global _search_engine
    if _search_engine is None:
        _search_engine = HybridSearchEngine()
    return _search_engine


@router.post("/", response_model=SearchResponse)
async def search(
    payload: SearchRequest,
    anonymous: bool = Depends(get_anonymous_mode),
    db: AsyncSession = Depends(get_db),
):
    """
    Hybrid search over 900+ Pakistani statutes and court judgments.
    Supports English and Urdu queries via CLIR pipeline.
    """
    engine = get_search_engine()
    results = await engine.search(
        query=payload.query,
        language=payload.language,
        category=payload.category,
        search_type=payload.search_type,
        top_k=payload.top_k,
    )
    return results


@router.get("/categories")
async def get_categories():
    """Return all available statute categories."""
    return {
        "categories": [
            "Constitutional", "Criminal", "Civil", "Family",
            "Labour", "Commercial", "Property", "Tax",
            "Administrative", "Environmental", "General",
        ]
    }
