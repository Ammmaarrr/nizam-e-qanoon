"""
Sentence-Transformer embedding service.
Loads once and serves embedding requests for both indexing and retrieval.
"""

import asyncio
import logging
from typing import List
import numpy as np
from sentence_transformers import SentenceTransformer

from app.core.config import settings

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Thread-safe embedding service wrapping SentenceTransformer."""

    def __init__(self):
        logger.info("Loading embedding model: %s", settings.EMBEDDING_MODEL)
        self._model = SentenceTransformer(settings.EMBEDDING_MODEL)
        logger.info("Embedding model loaded. Dimension: %d", self._model.get_sentence_embedding_dimension())

    def embed(self, texts: List[str]) -> np.ndarray:
        """Synchronous embedding — call from thread pool in async context."""
        return self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False)

    async def aembed(self, texts: List[str]) -> np.ndarray:
        """Async wrapper — offloads to thread pool to avoid blocking event loop."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.embed, texts)

    def embed_single(self, text: str) -> np.ndarray:
        return self.embed([text])[0]

    async def aembed_single(self, text: str) -> np.ndarray:
        vecs = await self.aembed([text])
        return vecs[0]


# Module-level singleton
_embedder: EmbeddingService | None = None


def get_embedder() -> EmbeddingService:
    global _embedder
    if _embedder is None:
        _embedder = EmbeddingService()
    return _embedder
