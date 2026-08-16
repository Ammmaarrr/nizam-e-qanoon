"""
Full Q&A RAG pipeline:
Translate → BM25 Search → Vector Search → Merge → Cross-Encoder Gate → LLM → Translate Back

Anti-hallucination is guaranteed by:
1. Cross-Encoder threshold gate (no context = no generation)
2. LLM system prompt strictly forbids using training knowledge
3. Context-only fallback if model unavailable
"""

import logging
from typing import List

from app.core.config import settings
from app.schemas.qa import QAResponse, SourceDocument
from app.services.rag.bm25_search import get_bm25
from app.services.rag.embedder import get_embedder
from app.services.rag.llm_service import get_llm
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


class QAPipeline:
    async def answer(
        self,
        question: str,
        language: str = "en",
        anonymous: bool = False,
        conversation_history: List[dict] = None,
    ) -> QAResponse:

        # ── Step 1: CLIR — translate Urdu question to English ───────────────
        search_question = question
        if language == "ur":
            translator = _get_translator()
            search_question = await translator.translate(question, "ur", "en")
            logger.info("CLIR Q: '%s' → '%s'", question[:60], search_question[:60])

        # ── Step 2: BM25 + Semantic hybrid retrieval ─────────────────────────
        bm25 = get_bm25()
        bm25_results = await bm25.asearch(search_question, top_k=settings.BM25_TOP_K)

        embedder = get_embedder()
        query_vec = await embedder.aembed_single(search_question)
        vector_engine = get_vector_engine()
        semantic_results = vector_engine.search_all(query_vec.tolist(), top_k=settings.SEMANTIC_TOP_K)

        # ── Step 3: Merge and deduplicate ─────────────────────────────────────
        candidates = {}
        for doc, score in bm25_results:
            key = (doc.get("doc_id"), doc.get("chunk_index", 0), doc.get("source_type"))
            if key not in candidates:
                candidates[key] = doc

        for payload, score in semantic_results:
            key = (payload.get("doc_id"), payload.get("chunk_index", 0), payload.get("source_type"))
            if key not in candidates:
                candidates[key] = payload

        candidate_list = list(candidates.values())

        # ── Step 4: Cross-Encoder reranking (anti-hallucination gate) ─────────
        reranker = get_reranker()
        reranked = await reranker.arerank(
            search_question, candidate_list, top_k=settings.RERANK_TOP_K
        )

        # ── Step 5: LLM generation (or insufficient_context if gate blocked) ───
        context_chunks = [chunk for chunk, score in reranked]
        llm = get_llm()
        result = await llm.agenerate(search_question, context_chunks)

        answer_text = result["answer"]
        confidence = result["confidence"]

        # ── Step 6: Translate answer back to Urdu if needed ──────────────────
        if language == "ur" and confidence != "insufficient_context":
            translator = _get_translator()
            answer_text = await translator.translate(answer_text, "en", "ur")

        # ── Step 7: Build source citations ────────────────────────────────────
        sources = []
        for chunk, score in reranked:
            sources.append(
                SourceDocument(
                    source_type=chunk.get("source_type", "statute"),
                    title=chunk.get("title", ""),
                    citation=chunk.get("citation"),
                    section=None,
                    snippet=chunk.get("text", "")[:200],
                    relevance_score=round(score, 4),
                )
            )

        return QAResponse(
            question=question,
            answer=answer_text,
            answer_language=language,
            sources=sources,
            confidence=confidence,
            disclaimer="",  # filled by route handler
            anonymous=anonymous,
        )
