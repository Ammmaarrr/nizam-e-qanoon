# `app/` — FastAPI application root

```
app/
├── main.py        Creates the FastAPI instance, mounts CORS, includes routers, runs `init_db()` on startup.
├── core/          Config, JWT/security, logging, DI helpers (`deps.py`).
├── db/            Async SQLAlchemy engine + `Base` + `init_db()`.
├── models/        ORM entities — one file per aggregate.
├── schemas/       Pydantic v2 request/response models (mirror routes).
├── api/routes/    HTTP routers, one file per resource.
└── services/      Business logic. Routes are thin; services do the real work.
```

## Dependency flow

```
api/routes  →  services  →  models + schemas  →  db.session
                 ↓
           core/deps, core/security, core/config
```

Routes should never touch `engine` directly — always go through `Depends(get_db)` from `core/deps.py`.

## Startup sequence (`main.py`)

1. Build `Settings()` (reads `.env`).
2. Instantiate FastAPI with `/api/docs` and `/api/redoc`.
3. Attach CORS using `ALLOWED_ORIGINS`.
4. Include every router under prefix `/api/v1`.
5. On startup: `await init_db()` → creates tables if missing (dev only; use Alembic in prod).

## Adding a new resource — checklist

1. `models/<name>.py` — SQLAlchemy ORM class inheriting from `Base`.
2. `schemas/<name>.py` — Pydantic `Create`, `Update`, `Read` models.
3. `services/<name>/…` — business logic, never returns ORM objects across the boundary.
4. `api/routes/<name>.py` — router with `prefix=/<name>`, tags, dependencies.
5. Register the router in `main.py`.
6. Import the new model in `db/session.py::init_db()` so `Base.metadata` sees it.
