"""
Hybrid Search Engine — merges BM25 lexical + Sentence-Transformer semantic results,
then applies Cross-Encoder reranking.

Pipeline:
1. If Urdu query → translate to English (CLIR)
2. BM25 search (top-K)
3. Dense vector search (top-K)
4. Merge + deduplicate
5. Cross-Encoder reranking
6. Return SearchResponse
"""

import logging
from typing import List, Optional

from app.core.config import settings
from app.schemas.search import SearchResponse, SearchResult
from app.services.rag.bm25_search import get_bm25
from app.services.rag.embedder import get_embedder
from app.services.rag.reranker import get_reranker
from app.services.rag.vector_search import get_vector_engine
from app.services.translation.translator import LegalTranslator

logger = logging.getLogger(__name__)

_translator: LegalTranslator | None = None


def _get_translator() -> LegalTranslator:
    global _translator
    if _translator is None:
        _translator = LegalTranslator()
    return _translator


class HybridSearchEngine:
    async def search(
        self,
        query: str,
        language: str = "en",
        category: Optional[str] = None,
        search_type: str = "hybrid",
        top_k: int = 10,
    ) -> SearchResponse:
        translated_query = None

        # ── Step 1: CLIR — translate Urdu to English ────────────────────────
        search_query = query
        if language == "ur":
            translator = _get_translator()
            search_query = await translator.translate(query, "ur", "en")
            translated_query = search_query
            logger.info("CLIR: '%s' → '%s'", query, search_query)

        candidates: List[dict] = []

        # ── Step 2: BM25 lexical search ─────────────────────────────────────
        if search_type in ("bm25", "hybrid"):
            bm25 = get_bm25()
            bm25_results = await bm25.asearch(
                search_query, top_k=settings.BM25_TOP_K, category=category
            )
            for doc, score in bm25_results:
                doc["_bm25_score"] = score
                candidates.append(doc)

        # ── Step 3: Dense vector search ──────────────────────────────────────
        if search_type in ("semantic", "hybrid"):
            embedder = get_embedder()
            query_vec = await embedder.aembed_single(search_query)
            vector_engine = get_vector_engine()
            semantic_results = vector_engine.search_all(
                query_vec.tolist(), top_k=settings.SEMANTIC_TOP_K, category=category
            )
            for payload, score in semantic_results:
                payload["_semantic_score"] = score
                candidates.append(payload)

        # ── Step 4: Deduplicate by (doc_id, chunk_index) ────────────────────
        seen = set()
        deduped = []
        for c in candidates:
            key = (c.get("doc_id"), c.get("chunk_index", 0), c.get("source_type"))
            if key not in seen:
                seen.add(key)
                deduped.append(c)

        # ── Step 5: Cross-Encoder reranking ──────────────────────────────────
        reranker = get_reranker()
        reranked = await reranker.arerank(search_query, deduped, top_k=top_k)

        # ── Step 6: Build response ────────────────────────────────────────────
        results = []
        for chunk, score in reranked:
            results.append(
                SearchResult(
                    id=str(chunk.get("doc_id", "")),
                    source_type=chunk.get("source_type", "statute"),
                    title=chunk.get("title", ""),
                    snippet=chunk.get("text", "")[:300],
                    relevance_score=round(score, 4),
                    citation=chunk.get("citation"),
                    category=chunk.get("category"),
                )
            )

        return SearchResponse(
            query=query,
            results=results,
            total=len(results),
            search_type=search_type,
            translated_query=translated_query,
        )
