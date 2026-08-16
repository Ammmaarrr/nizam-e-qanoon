"""
Cross-Encoder reranker — the anti-hallucination gate.

After hybrid retrieval, all candidate chunks are scored by the Cross-Encoder.
Only chunks above RELEVANCE_THRESHOLD proceed to the LLM generation stage.
This prevents the LLM from answering when no relevant context is found.
"""

import asyncio
import logging
from typing import List, Tuple

from sentence_transformers import CrossEncoder

from app.core.config import settings

logger = logging.getLogger(__name__)


class CrossEncoderReranker:
    def __init__(self):
        logger.info("Loading Cross-Encoder reranker: %s", settings.RERANKER_MODEL)
        self._model = CrossEncoder(settings.RERANKER_MODEL, max_length=512)
        logger.info("Cross-Encoder loaded.")

    def rerank(
        self,
        query: str,
        candidates: List[dict],
        top_k: int = 5,
    ) -> List[Tuple[dict, float]]:
        """
        Score each candidate chunk with the Cross-Encoder.
        Returns top_k chunks sorted by score, filtered by RELEVANCE_THRESHOLD.

        If no chunk passes the threshold, returns empty list — this is the
        anti-hallucination gate that prevents the LLM from generating.
        """
        if not candidates:
            return []

        pairs = [(query, c.get("text", "")) for c in candidates]
        scores = self._model.predict(pairs)

        ranked = sorted(zip(candidates, scores), key=lambda x: x[1], reverse=True)

        # Apply relevance threshold — anti-hallucination gate
        above_threshold = [
            (chunk, float(score))
            for chunk, score in ranked
            if float(score) >= settings.RELEVANCE_THRESHOLD
        ]

        if not above_threshold:
            logger.info(
                "No chunks above relevance threshold (%.2f). "
                "Returning insufficient_context to prevent hallucination.",
                settings.RELEVANCE_THRESHOLD,
            )
            return []

        return above_threshold[:top_k]

    async def arerank(
        self, query: str, candidates: List[dict], top_k: int = 5
    ) -> List[Tuple[dict, float]]:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.rerank, query, candidates, top_k)


_reranker: CrossEncoderReranker | None = None


def get_reranker() -> CrossEncoderReranker:
    global _reranker
    if _reranker is None:
        _reranker = CrossEncoderReranker()
    return _reranker
