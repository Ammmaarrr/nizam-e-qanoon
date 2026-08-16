# Backend — Claude context

FastAPI backend for Nizam-e-Qanoon. Async everywhere (SQLAlchemy 2.0 async, asyncpg, httpx). Python 3.11+.

## Layout

```
backend/
├── app/
│   ├── main.py              FastAPI app + CORS + routers + startup hooks
│   ├── core/
│   │   ├── config.py        Pydantic Settings (reads .env)
│   │   └── security.py      JWT, password hashing
│   ├── db/
│   │   └── session.py       Async engine + sessionmaker + init_db
│   ├── models/              SQLAlchemy ORM: user, statute, judgment,
│   │                        citation, procedure, document_template
│   ├── schemas/             Pydantic v2 request/response models
│   ├── api/                 Routers (v1)
│   └── services/            RAG pipeline, translation, doc factory, scrapers
├── supabase/
│   └── local_init.sql       Local-postgres schema (no Supabase auth RLS)
├── .env                     Secrets — gitignored
└── test_connection.py       DB probe: local → pooler → direct
```

## Environment (`.env`)

All settings flow through `app/core/config.py → Settings`. Key values:

- `DATABASE_URL` — async SQLAlchemy URL. Default points at the Supabase direct host; local Docker fallback is commented.
- `SUPABASE_URL` / `SUPABASE_ANON_KEY` / `SUPABASE_SERVICE_KEY`
- `QDRANT_URL`, `VECTOR_DIMENSION=384` (MiniLM-L6)
- `RELEVANCE_THRESHOLD=0.5` — anti-hallucination floor. Do not lower without evaluating recall.
- `ALLOWED_ORIGINS` — JSON list; includes Flutter web (9090 currently, plus legacy 3000/8080/50505/50000/5500), emulator host (`10.0.2.2:8000`), and `127.0.0.1:8000`.

## DB session (`app/db/session.py`) — non-obvious config

Two production-critical tweaks that already burned us once:

```python
# SSL context ONLY when talking to Supabase/pooler hosts (local Docker must not use it)
if "supabase" in settings.DATABASE_URL or "pooler" in settings.DATABASE_URL:
    _ssl_context = ssl.create_default_context()
    _ssl_context.check_hostname = False
    _ssl_context.verify_mode = ssl.CERT_NONE
    _connect_args["ssl"] = _ssl_context

engine = create_async_engine(
    ...,
    pool_pre_ping=True,   # fixes "connection is closed" on idle conns
    pool_recycle=300,     # recycle every 5 min (Supabase drops idle ~10 min)
)
```

## Models — gotchas

- **`procedure.vector_indexed` must be `Boolean`**, not `Integer`. Postgres boolean columns reject integer defaults and you get `column "vector_indexed" is of type boolean but expression is of type integer` during seeding. Import `Boolean` from `sqlalchemy` and use `mapped_column(Boolean, default=False)`.
- `citations` has a Postgres enum `citation_type_enum`. The local-init SQL creates it; verify via `test_connection.py`.

## RAG pipeline (services/)

Order of operations for a query:

1. Language detect → if Urdu, NLLB-200 to English (CLIR).
2. BM25 top-K (`BM25_TOP_K=20`) over `data/bm25_index/`.
3. Semantic top-K (`SEMANTIC_TOP_K=20`) over Qdrant collections (`statutes`, `judgments`, `procedures`).
4. Merge → cross-encoder rerank → top-`RERANK_TOP_K=5`.
5. **Gate:** drop any chunk with rerank score < `RELEVANCE_THRESHOLD`.
6. If no chunks survive → return "I cannot answer this from the indexed corpus" (do not call LLM).
7. Otherwise build grounded prompt with citations and call the LoRA-fine-tuned Llama-3.

## Launch

```bat
cd D:\fyp\backend
venv\Scripts\activate
uvicorn app.main:app --reload --port 8000
```

Or use `D:\fyp\start_backend.bat` (brings up Docker first, then uvicorn).

## Test DB connectivity

```bat
cd D:\fyp\backend
python test_connection.py
```

Probes local Docker → pooler → Supabase direct and reports which works, table count, and the enum status.
