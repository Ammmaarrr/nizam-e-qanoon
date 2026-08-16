---
tags:
  - backend
  - fastapi
---
# Backend

## Role
The backend owns API routing, auth, retrieval orchestration, document generation, and persistence.

## Key Files
- `backend/app/main.py` for FastAPI app wiring
- `backend/app/core/config.py` for environment settings
- `backend/app/db/session.py` for async engine and session setup
- `backend/supabase/local_init.sql` for local schema bootstrap if needed

## Environment Notes
- `DATABASE_URL` defaults toward Supabase direct when available.
- Local Docker Postgres is the fallback when direct access is unavailable.
- `RELEVANCE_THRESHOLD=0.5` is a safety gate and should not be lowered casually.

## Runbook
- Start the full backend stack with `D:\fyp\start_backend.bat`
- Run the API directly from `D:\fyp\backend` with Uvicorn if needed
- Use `python test_connection.py` to probe local, pooler, and direct DB options
