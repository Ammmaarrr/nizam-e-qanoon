"""
BM25 lexical search engine over Pakistani statutes and judgments.
Uses rank_bm25 library. Index is built at startup and persisted to disk.
"""

import asyncio
import json
import logging
import pickle
from pathlib import Path
from typing import List, Optional, Tuple

from rank_bm25 import BM25Okapi

from app.core.config import settings

logger = logging.getLogger(__name__)

INDEX_FILE = Path(settings.BM25_INDEX_PATH) / "bm25_index.pkl"
DOCS_FILE = Path(settings.BM25_INDEX_PATH) / "bm25_docs.json"


def _tokenize(text: str) -> List[str]:
    """Simple whitespace + lowercase tokenizer."""
    return text.lower().split()


class BM25SearchEngine:
    def __init__(self):
        self._index: Optional[BM25Okapi] = None
        self._documents: List[dict] = []  # [{id, source_type, title, text, category, citation}]
        self._load_index()

    def _load_index(self) -> None:
        if INDEX_FILE.exists() and DOCS_FILE.exists():
            logger.info("Loading BM25 index from disk...")
            with open(INDEX_FILE, "rb") as f:
                self._index = pickle.load(f)
            with open(DOCS_FILE, "r", encoding="utf-8") as f:
                self._documents = json.load(f)
            logger.info("BM25 index loaded: %d documents", len(self._documents))
        else:
            logger.info("No BM25 index found — will be built after data ingestion.")

    def build_index(self, documents: List[dict]) -> None:
        """
        Build BM25 index from a list of document dicts.
        Each dict must have: {id, source_type, title, text, category, citation (optional)}
        """
        logger.info("Building BM25 index for %d documents...", len(documents))
        self._documents = documents
        corpus = [_tokenize(doc["text"]) for doc in documents]
        self._index = BM25Okapi(corpus)

        Path(settings.BM25_INDEX_PATH).mkdir(parents=True, exist_ok=True)
        with open(INDEX_FILE, "wb") as f:
            pickle.dump(self._index, f)
        with open(DOCS_FILE, "w", encoding="utf-8") as f:
            json.dump(documents, f, ensure_ascii=False)
        logger.info("BM25 index built and saved.")

    def search(
        self,
        query: str,
        top_k: int = 20,
        category: Optional[str] = None,
    ) -> List[Tuple[dict, float]]:
        """
        Search BM25 index. Returns list of (document, score) tuples.
        """
        if self._index is None or not self._documents:
            logger.warning("BM25 index not built yet.")
            return []

        tokenized_query = _tokenize(query)
        scores = self._index.get_scores(tokenized_query)

        # pair docs with scores
        doc_scores = list(zip(self._documents, scores))

        # filter by category
        if category:
            doc_scores = [(d, s) for d, s in doc_scores if d.get("category") == category]

        # sort descending by score
        doc_scores.sort(key=lambda x: x[1], reverse=True)

        return doc_scores[:top_k]

    async def asearch(
        self, query: str, top_k: int = 20, category: Optional[str] = None
    ) -> List[Tuple[dict, float]]:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.search, query, top_k, category)


_bm25: BM25SearchEngine | None = None


def get_bm25() -> BM25SearchEngine:
    global _bm25
    if _bm25 is None:
        _bm25 = BM25SearchEngine()
    return _bm25
