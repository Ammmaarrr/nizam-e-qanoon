---
tags:
  - architecture
  - overview
---
# Architecture

Nizam-e-Qanoon is a bilingual legal assistant with a grounded retrieval pipeline.

## Stack
- Mobile: Flutter 3.32.6
- API: FastAPI, SQLAlchemy async, Pydantic v2
- DB: Supabase PostgreSQL with local Docker fallback
- Vector DB: Qdrant
- Retrieval: BM25 + sentence-transformers + cross-encoder rerank
- Generation: Llama-3-8B-Instruct with LoRA/QLoRA adapter
- Translation: NLLB-200 Urdu <-> English
- Document generation: LaTeX + Jinja2

## Guardrails
- Answers must be grounded in retrieved chunks.
- Retrieval below the relevance threshold must be blocked.
- Official government sources only for external legal links.
- Bilingual output is the default for user-facing text.

## Data Flow
1. User query enters the backend.
2. Language detection handles Urdu and English.
3. Retrieval pulls candidates from BM25 and Qdrant.
4. Reranking filters weak matches.
5. The grounded prompt is assembled from surviving chunks.
6. The model answers only from the retrieved evidence.
