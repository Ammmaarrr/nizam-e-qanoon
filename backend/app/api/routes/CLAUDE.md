# `app/api/routes/` — HTTP endpoints

One router per resource. All mounted under `/api/v1` in `app/main.py`.

| File | Prefix | Purpose |
|---|---|---|
| `auth.py` | `/auth` | Register, login, refresh. Issues JWTs signed with `SECRET_KEY`. |
| `qa.py` | `/qa` | **Core RAG endpoint.** Accepts a question (English or Urdu) → returns grounded answer + citations. |
| `search.py` | `/search` | Hybrid BM25 + semantic search, returns ranked chunks (no LLM). |
| `citations.py` | `/citations` | Read/write the append-only citations table. Never updates — new version = new row. |
| `procedures.py` | `/procedures` | Step-by-step guides (e.g. "how to file an FIR"). |
| `documents.py` | `/documents` | POST produces a PDF via `services/document_factory`. |
| `translate.py` | `/translate` | Thin wrapper over NLLB-200 service for ad-hoc Urdu↔English. |
| `admin.py` | `/admin` | Ingest statute PDFs, rebuild BM25 / vector indexes, run scrapers. Protected. |

## Conventions

- Each file uses `APIRouter(prefix=..., tags=[...])`.
- Handlers are `async def`. Inject DB session via `db: AsyncSession = Depends(get_db)`.
- Auth-protected routes depend on `Depends(get_current_user)` from `core/deps.py`.
- Request/response bodies are Pydantic models from `app/schemas/` — never raw ORM objects.
- Errors: raise `HTTPException` with a meaningful `status_code` (404 for missing, 403 for forbidden, 422 handled automatically by Pydantic).

## The `/qa` contract (non-obvious)

The response shape is fixed because the mobile app depends on it:

```json
{
  "answer": "...",
  "citations": [{ "statute_id": 1, "section": "Art. 10-A", "score": 0.87, ... }],
  "language": "en" | "ur",
  "refused": false
}
```

`refused: true` is returned (with empty `citations`) when every retrieved chunk falls below `RELEVANCE_THRESHOLD`. Do not collapse this into an empty-answer response — the mobile app renders a distinct UI for refusals.
