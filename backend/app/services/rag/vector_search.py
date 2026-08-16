"""
Qdrant vector database interface for semantic search.
Stores dense embeddings of statute/judgment chunks for approximate-nearest-neighbor retrieval.
"""

import logging
import uuid
from typing import List, Optional, Tuple

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    VectorParams,
)

from app.core.config import settings
from app.services.rag.embedder import get_embedder

logger = logging.getLogger(__name__)

CHUNK_SIZE = 512        # characters per chunk
CHUNK_OVERLAP = 64      # characters overlap between chunks


def chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> List[str]:
    """Split text into overlapping chunks."""
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        chunks.append(text[start:end])
        if end == len(text):
            break
        start += size - overlap
    return chunks


class VectorSearchEngine:
    def __init__(self):
        self._client = QdrantClient(
            url=settings.QDRANT_URL,
            api_key=settings.QDRANT_API_KEY or None,
        )
        self._ensure_collections()

    def _ensure_collections(self) -> None:
        for collection in [
            settings.QDRANT_STATUTES_COLLECTION,
            settings.QDRANT_JUDGMENTS_COLLECTION,
            settings.QDRANT_PROCEDURES_COLLECTION,
        ]:
            existing = [c.name for c in self._client.get_collections().collections]
            if collection not in existing:
                logger.info("Creating Qdrant collection: %s", collection)
                self._client.create_collection(
                    collection_name=collection,
                    vectors_config=VectorParams(
                        size=settings.VECTOR_DIMENSION,
                        distance=Distance.COSINE,
                    ),
                )

    def index_document(
        self,
        doc_id: int,
        text: str,
        title: str,
        source_type: str,  # "statute" | "judgment" | "procedure"
        category: str = "General",
        citation: str = "",
    ) -> int:
        """Chunk document and upsert embeddings into Qdrant. Returns chunk count."""
        collection = self._get_collection(source_type)
        embedder = get_embedder()
        chunks = chunk_text(text)
        if not chunks:
            return 0

        embeddings = embedder.embed(chunks)

        points = []
        for i, (chunk, vector) in enumerate(zip(chunks, embeddings)):
            points.append(
                PointStruct(
                    id=str(uuid.uuid4()),
                    vector=vector.tolist(),
                    payload={
                        "doc_id": doc_id,
                        "chunk_index": i,
                        "text": chunk,
                        "title": title,
                        "source_type": source_type,
                        "category": category,
                        "citation": citation,
                    },
                )
            )

        self._client.upsert(collection_name=collection, points=points)
        logger.info("Indexed %d chunks for %s id=%d", len(chunks), source_type, doc_id)
        return len(chunks)

    def search(
        self,
        query_vector: List[float],
        source_type: str,
        top_k: int = 20,
        category: Optional[str] = None,
    ) -> List[Tuple[dict, float]]:
        """Semantic search over a collection. Returns [(payload, score)]."""
        collection = self._get_collection(source_type)

        query_filter = None
        if category:
            query_filter = Filter(
                must=[FieldCondition(key="category", match=MatchValue(value=category))]
            )

        results = self._client.search(
            collection_name=collection,
            query_vector=query_vector,
            limit=top_k,
            query_filter=query_filter,
            with_payload=True,
        )
        return [(r.payload, r.score) for r in results]

    def search_all(
        self,
        query_vector: List[float],
        top_k: int = 20,
        category: Optional[str] = None,
    ) -> List[Tuple[dict, float]]:
        """Search across statutes, judgments, and procedures."""
        results = []
        for source_type in ["statute", "judgment", "procedure"]:
            results.extend(self.search(query_vector, source_type, top_k, category))
        results.sort(key=lambda x: x[1], reverse=True)
        return results[:top_k]

    @staticmethod
    def _get_collection(source_type: str) -> str:
        mapping = {
            "statute": settings.QDRANT_STATUTES_COLLECTION,
            "judgment": settings.QDRANT_JUDGMENTS_COLLECTION,
            "procedure": settings.QDRANT_PROCEDURES_COLLECTION,
        }
        return mapping.get(source_type, settings.QDRANT_STATUTES_COLLECTION)


_vector_engine: VectorSearchEngine | None = None


def get_vector_engine() -> VectorSearchEngine:
    global _vector_engine
    if _vector_engine is None:
        _vector_engine = VectorSearchEngine()
    return _vector_engine
