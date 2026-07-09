"""
Vector store layer — ChromaDB with Ollama embeddings (nomic-embed-text).

Embedding model: nomic-embed-text (768-dim) via Ollama API.
Vector store: ChromaDB (persistent, SQLite-backed).
"""

import logging
import httpx
import chromadb
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)

OLLAMA_URL = "http://localhost:11434"
EMBED_MODEL = "nomic-embed-text"
CHROMA_DIR = Path(__file__).parent / "chroma_data"

# ============================================================
#  Ollama embedding function for ChromaDB
# ============================================================

class OllamaEmbeddingFunction:
    """ChromaDB-compatible embedding function using Ollama's /api/embeddings."""

    def __init__(self, model: str = EMBED_MODEL, url: str = OLLAMA_URL):
        self.model = model
        self.url = url

    def name(self) -> str:
        return f"ollama-{self.model}"

    def _embed(self, texts: list[str]) -> list[list[float]]:
        embeddings = []
        for text in texts:
            resp = httpx.post(
                f"{self.url}/api/embeddings",
                json={"model": self.model, "prompt": text},
                timeout=60.0,
            )
            resp.raise_for_status()
            embeddings.append(resp.json()["embedding"])
        return embeddings

    def __call__(self, input: list[str]) -> list[list[float]]:
        return self._embed(input)

    def embed_documents(self, input: list[str]) -> list[list[float]]:
        return self._embed(input)

    def embed_query(self, input: list[str]) -> list[list[float]]:
        return self._embed(input)


# ============================================================
#  ChromaDB client (persistent)
# ============================================================

_client: Optional[chromadb.ClientAPI] = None
_embed_fn: Optional[OllamaEmbeddingFunction] = None


def _get_client() -> chromadb.ClientAPI:
    global _client
    if _client is None:
        CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        _client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    return _client


def _get_embed_fn() -> OllamaEmbeddingFunction:
    global _embed_fn
    if _embed_fn is None:
        _embed_fn = OllamaEmbeddingFunction()
    return _embed_fn


# ============================================================
#  Collection management
# ============================================================

def get_collection(name: str = "case_documents"):
    """Get or create a ChromaDB collection."""
    client = _get_client()
    return client.get_or_create_collection(
        name=name,
        embedding_function=_get_embed_fn(),
        metadata={"hnsw:space": "cosine"},
    )


# ============================================================
#  Add documents (chunked)
# ============================================================

def add_chunks(collection_name: str, chunks: list[dict]):
    """
    Add document chunks to a collection.

    Each chunk is a dict with:
      - id: unique chunk ID
      - text: the chunk content
      - metadata: dict of metadata (case_id, doc_type, source, etc.)
    """
    if not chunks:
        return
    coll = get_collection(collection_name)
    coll.add(
        ids=[c["id"] for c in chunks],
        documents=[c["text"] for c in chunks],
        metadatas=[c.get("metadata", {}) for c in chunks],
    )


# ============================================================
#  Query (RAG retrieval)
# ============================================================

def query_collection(collection_name: str, query_text: str,
                     n_results: int = 5,
                     where: Optional[dict] = None) -> list[dict]:
    """Semantic search over a collection."""
    coll = get_collection(collection_name)
    if coll.count() == 0:
        return []

    kwargs = {
        "query_texts": [query_text],
        "n_results": min(n_results, coll.count()),
    }
    if where:
        kwargs["where"] = where

    results = coll.query(**kwargs)

    hits = []
    for i in range(len(results["ids"][0])):
        hits.append({
            "id": results["ids"][0][i],
            "text": results["documents"][0][i],
            "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
            "distance": results["distances"][0][i] if results["distances"] else 0,
        })
    return hits


def search_statutes(query: str, n: int = 3) -> list[dict]:
    """Semantic search over the statutes collection."""
    return query_collection("statutes", query, n)


def search_all(query: str, case_id: str = None, n: int = 3) -> dict:
    """Search across all collections and return combined results."""
    evidence_where = {"case_id": case_id} if case_id else None
    return {
        "evidence": query_collection("evidence", query, n, evidence_where),
        "statutes": query_collection("statutes", query, n),
        "judgments": query_collection("judgments", query, n),
    }


# ============================================================
#  Utility
# ============================================================

def collection_stats() -> dict:
    """Return count of documents in each collection."""
    client = _get_client()
    stats = {}
    for name in ["case_documents", "evidence", "statutes", "judgments"]:
        try:
            coll = client.get_collection(name, embedding_function=_get_embed_fn())
            stats[name] = coll.count()
        except Exception as e:
            log.warning("collection_stats: %s — %s", name, e)
            stats[name] = 0
    return stats


def delete_collection(name: str):
    client = _get_client()
    try:
        client.delete_collection(name)
    except Exception as e:
        log.warning("delete_collection(%s) failed: %s", name, e)
