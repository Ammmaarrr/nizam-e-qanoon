# Nizam-e-Qanoon — Project Context for Claude

> **نظام قانون** — Pakistan's First Intelligent Legal Infrastructure
> Final Year Project. Production-grade, mobile-first, bilingual (English/Urdu) legal assistant with a zero-hallucination RAG pipeline.

---

## 1. Repository layout

```
D:/fyp/
├── backend/         FastAPI + SQLAlchemy async + Pydantic v2
├── mobile/          Flutter 3.32.6 app (Android, Web, Windows)
├── ml/              LoRA/QLoRA training, evaluation, embeddings
├── data/            Scraped statutes, BM25 index, generated PDFs, LaTeX templates
├── docker-compose.yml   postgres:16 (fallback) + qdrant
├── start_backend.bat    One-shot launcher (starts Docker then uvicorn)
├── .mcp.json        Claude Code MCP servers (Supabase)
├── obsidian-vault/  Cross-linked project notes (Obsidian + Claude reference, see §1a)
└── SETUP.md         Human-facing setup guide
```

Per-area context lives in:
- `backend/CLAUDE.md`
- `mobile/CLAUDE.md`
- `ml/CLAUDE.md`

### 1a. Obsidian vault — read this when you need cross-cutting context

`obsidian-vault/` is a linked note graph covering the whole project, not just one area. It exists for humans in Obsidian **and** for Claude — consult it (via Read/Grep, no Obsidian app needed) instead of re-deriving architecture from scratch when a task spans multiple areas or needs a quick orientation:

- `obsidian-vault/Home.md` — entry point, links to everything below.
- `obsidian-vault/mocs/Project Map.md` — hub linking to this file and all three per-area `CLAUDE.md` files.
- `obsidian-vault/notes/Architecture.md` — full stack + data flow in one place (mobile → API → retrieval → LLM).
- `obsidian-vault/notes/Backend.md`, `Mobile.md`, `ML.md` — condensed per-area summaries, useful as a faster first read than the full per-area `CLAUDE.md`.
- `obsidian-vault/notes/Runbook.md` — every "how do I start X" command in one file.
- `obsidian-vault/notes/Decisions.md` — open/settled project decisions not captured elsewhere.

**Keep it in sync:** this root `CLAUDE.md` and the per-area `CLAUDE.md` files are the source of truth. When you edit facts here (ports, stack, conventions, quirks) that are also summarized in the vault, update the matching vault note in the same change — stale vault notes are worse than no vault, since they'll mislead a future session that trusts them.

---

## 2. Architecture at a glance

| Layer | Tech |
|---|---|
| Mobile client | Flutter 3.32.6, Riverpod, go_router, Dio |
| API | FastAPI (async), Pydantic v2, SQLAlchemy 2.0 async |
| Primary DB | Supabase PostgreSQL (hosted) — fallback: local postgres:16 via Docker |
| Vector DB | Qdrant (local Docker, port 6333) |
| Retrieval | BM25 + sentence-transformers (MiniLM-L6) semantic + cross-encoder rerank |
| LLM | Llama-3-8B-Instruct fine-tuned via LoRA/QLoRA 4-bit |
| Translation | NLLB-200 (Urdu ↔ English CLIR) |
| Doc generation | LaTeX + Jinja2 (custom `<<>>` delimiters) → pdflatex |
| Cache (optional) | Redis |

Anti-hallucination gate: retrieval chunks scoring below `RELEVANCE_THRESHOLD=0.5` are **blocked** from ever reaching the LLM.

---

## 3. Current running ports

| Service | URL |
|---|---|
| FastAPI backend | http://localhost:8000  (docs at `/api/docs`) |
| Qdrant | http://localhost:6333 |
| Local Postgres fallback | localhost:5432 (only when Supabase direct is unreachable) |
| Flutter web | http://localhost:9090 (ports 3000/8080 conflict with Windows Hyper-V reservations) |

---

## 4. Critical conventions — read before editing

1. **Zero hallucination.** Every factual answer must cite a retrieved chunk. No free-form LLM generation for legal content.
2. **Official sources only.** Government portal URLs are hard-coded in `mobile/lib/core/constants/app_constants.dart` — never AI-generated, never scraped from unofficial sites.
3. **Bilingual by default.** Every user-facing string must have English + Urdu. Use NLLB-200 for on-the-fly translation, not manual re-entry.
4. **Secrets live in `.env`.** Never hard-code API keys, DB passwords, or JWT secrets in source. `.env` is `.gitignore`d.
5. **Citations are immutable.** The `citations` table is append-only. Update = insert new row with new `version`.

---

## 5. Known environment quirks (this machine)

These have bitten us — keep them in mind before spending time debugging:

- **Supabase direct host is IPv6-only.** `db.iitzwsblkntwtcflqcap.supabase.co` has no A record. If `getaddrinfo failed`, the network is IPv4-only → switch networks or use the local Docker postgres fallback (commented alt `DATABASE_URL` in `backend/.env`).
- **Supabase session pooler returned "Tenant or user not found"** on all 14 AWS regions — the project's pooler isn't provisioned. Don't waste time on pooler URLs; use direct or local.
- **C: drive is full (0 GB free).** AVD was relocated to `D:\android_avd` via `ANDROID_AVD_HOME` registry entry. Do not let tools default-install to `C:` unless space is freed.
- **Windows Developer Mode must be enabled** for Flutter Windows desktop builds (required for plugin symlinks). Open via `ms-settings:developers`.
- **Flutter 3.32.6 renamed `CardTheme` → `CardThemeData`** for the `cardTheme` slot on `ThemeData`. Same for a few other theme-data classes.
- **Ports 3000 / 8080 / 54321** are reserved by Windows Hyper-V. Flutter web runs on **9090**.

---

## 6. Launch commands

```bat
REM Full backend stack (Docker + uvicorn)
D:\fyp\start_backend.bat

REM Flutter web
cd D:\fyp\mobile && flutter run -d chrome --web-port 9090

REM Flutter Android (once emulator is up)
cd D:\fyp\mobile && flutter run -d emulator-5554
```

---

## 7. MCP servers

Declared in `.mcp.json` (project scope):

- `supabase` — HTTP MCP at `https://mcp.supabase.com/mcp?project_ref=iitzwsblkntwtcflqcap`

Use it for schema introspection, row queries, and migrations instead of hand-writing SQL where possible.

---

## 8. What is NOT done yet

- Statute PDFs from pakistancode.gov.pk are **not** downloaded (manual step).
- BM25 and vector indexes are **not** built (needs admin API call after ingestion).
- LoRA fine-tune is **not** trained — only the training scripts exist in `ml/training/`.
- Android emulator is not currently running (disk-space blocker on C:).
- Windows desktop build is gated on Developer Mode.
