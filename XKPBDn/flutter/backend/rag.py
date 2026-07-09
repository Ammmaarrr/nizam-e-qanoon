"""
RAG retrieval layer — query the vector store before every LLM call
and inject relevant context into the prompt.

Usage in server.py:
    from rag import enrich_prompt
    enriched = enrich_prompt(base_prompt, query="CDR chain of custody", case_id="c1")
    result = await llm(enriched)
"""

import logging
import vector_store as vs

log = logging.getLogger(__name__)

# ============================================================
#  Core retrieval
# ============================================================

def retrieve(query: str, case_id: str = None,
             collections: list[str] = None,
             top_k: int = 4,
             max_distance: float = 1.5) -> list[dict]:
    """
    Semantic search across collections. Returns the top-K most relevant
    chunks sorted by distance (closest first).
    """
    if collections is None:
        collections = ["evidence", "statutes", "judgments"]

    all_hits = []
    for coll in collections:
        try:
            where = {"case_id": case_id} if case_id else None
            hits = vs.query_collection(coll, query, n_results=top_k, where=where)
            for h in hits:
                h["collection"] = coll
            all_hits.extend(hits)
        except Exception as e:
            log.warning("RAG retrieve failed on collection %s: %s", coll, e)
            continue

    # Filter by distance threshold and sort
    all_hits = [h for h in all_hits if h.get("distance", 999) <= max_distance]
    all_hits.sort(key=lambda h: h.get("distance", 999))

    return all_hits[:top_k]


# ============================================================
#  Format retrieved chunks for prompt injection
# ============================================================

def format_context(hits: list[dict]) -> str:
    """Format retrieved chunks into a context block for prompt injection."""
    if not hits:
        return ""

    lines = ["RETRIEVED CONTEXT (from case documents — use if relevant):"]
    for i, h in enumerate(hits, 1):
        source = h.get("metadata", {}).get("source", "unknown")
        coll = h.get("collection", "")
        doc_type = h.get("metadata", {}).get("doc_type", "")
        label = f"[{coll}/{doc_type}]" if doc_type else f"[{coll}]"
        text = h.get("text", "").strip()
        # Truncate very long chunks
        if len(text) > 600:
            text = text[:600] + "..."
        lines.append(f"  {i}. {label} ({source}): {text}")

    return "\n".join(lines)


# ============================================================
#  High-level: enrich a prompt with RAG context
# ============================================================

def enrich_prompt(base_prompt: str, query: str,
                  case_id: str = None,
                  collections: list[str] = None,
                  top_k: int = 4) -> str:
    """
    The main entry point. Given a base prompt and a query,
    retrieve relevant chunks and prepend them to the prompt.
    """
    hits = retrieve(query, case_id, collections, top_k)
    context_block = format_context(hits)

    if not context_block:
        return base_prompt

    return f"{context_block}\n\n{base_prompt}"


# ============================================================
#  Specialized retrievers for different agent types
# ============================================================

def enrich_opponent(base_prompt: str, user_arg: str, case_id: str = "c1") -> str:
    """Retrieve evidence and precedents relevant to the user's argument."""
    if not user_arg:
        return base_prompt
    return enrich_prompt(base_prompt, user_arg, case_id,
                         collections=["evidence", "judgments"], top_k=3)


def enrich_judge(base_prompt: str, user_arg: str, zara_text: str = "",
                 case_id: str = "c1") -> str:
    """Retrieve context for the judge based on both counsels' arguments."""
    query = f"{user_arg} {zara_text}".strip()
    if not query:
        return base_prompt
    return enrich_prompt(base_prompt, query, case_id,
                         collections=["evidence", "judgments", "statutes"], top_k=3)


def enrich_witness(base_prompt: str, question: str, case_id: str = "c1") -> str:
    """Retrieve evidence relevant to the question being asked."""
    if not question:
        return base_prompt
    return enrich_prompt(base_prompt, question, case_id,
                         collections=["evidence"], top_k=2)


def enrich_verdict(base_prompt: str, transcript: str, case_id: str = "c1") -> str:
    """Retrieve precedents and key evidence for the verdict."""
    # Use last ~200 words of transcript as the query
    words = transcript.split()
    query = " ".join(words[-200:]) if len(words) > 200 else transcript
    return enrich_prompt(base_prompt, query, case_id,
                         collections=["judgments", "evidence"], top_k=4)


def enrich_objection(base_prompt: str, user_arg: str, case_id: str = "c1") -> str:
    """Retrieve statutes relevant to the objection check."""
    if not user_arg:
        return base_prompt
    return enrich_prompt(base_prompt, user_arg, case_id,
                         collections=["statutes", "evidence"], top_k=2)
