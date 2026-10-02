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
├── simulation/      Aim 10 — Evidence-Grounded Virtual Appellate Courtroom (standalone FastAPI + Flutter, see §1b)
└── SETUP.md         Human-facing setup guide
```

Per-area context lives in:
- `backend/CLAUDE.md`
- `mobile/CLAUDE.md`
- `ml/CLAUDE.md`

### 1a. Obsidian vault — read this when you need cross-cutting context

`obsidian-vault/` is a linked note graph covering the whole project, not just one area. It exists for humans in Obsidian **and** for Claude — consult it (via Read/Grep, no Obsidian app needed) instead of re-deriving architecture from scratch when a task spans multiple areas or needs a quick orientation:

- `obsidian-vault/Home.md` — entry point, links to everything below.
- `obsidian-vault/output/Project Memory.md` — current project facts, boundaries, open questions, and decision context.
- `obsidian-vault/output/Project Map.md` — repository hub and useful paths.
- `obsidian-vault/raw/` — source notes: Architecture, Backend, Mobile, ML, Runbook, Decisions, and Courtroom Simulation.
- `obsidian-vault/wiki/Knowledge Index.md` — reusable technical concepts linked back to raw sources and external explainers.

For a quick task orientation, start with `output/Project Memory.md`; use `raw/` for project facts and `wiki/` only for contextual knowledge. Wikipedia is explanatory, not an authority for legal or implementation claims.

**Keep it in sync:** this root `CLAUDE.md` and the per-area `CLAUDE.md` files are the source of truth. When you edit facts here (ports, stack, conventions, quirks) that are also summarized in the vault, update the matching vault note in the same change — stale vault notes are worse than no vault, since they'll mislead a future session that trusts them.

### 1b. `simulation/` — Aim 10 virtual courtroom (standalone, not wired to `backend/`)

Educational research prototype for a fictional appeal (Ahmed Khan v. The State) before the Lahore High Court, evaluating whether a case-grounded standing-burden prompt (`judge_v1`) reduces judicial sycophancy to advocate pressure vs. a naive baseline (`judge_v0`), adapted from Zhang et al. arXiv:2603.04718.

- Own FastAPI service (`simulation/service/`, port **8100**) + own Flutter app (`simulation/courtroom_app/`) — **does not** share `backend/` or `mobile/`.
- LLM: local Ollama (`qwen3:4b`, frozen digest) by default; scripted mode for demos (`NQ_LLM_MODE=scripted`, always visibly labelled); Google AI Studio (`gemini-3.6-flash`) only for interactive dev, never for the frozen v0/v1 comparison.
- Legal content is closed to one reviewed authority packet in `simulation/legal/cases/ahmed_appeal/` — the service rejects citations outside it. User-built practice cases (browser builder at `http://127.0.0.1:8100/builder`, `service/app/cases.py`) get their own packet under `service/runtime/user_cases/` (git-ignored), cite only the official catalogue `simulation/legal/authority_catalogue.yaml` or user-confirmed official-host sources, and are always labelled unreviewed; uploaded case files are read in memory and never sent to a cloud model. The frozen study endpoint still accepts only `ahmed_appeal`.
- Evaluation pipeline (`simulation/evaluation/`): matched probes, blinded dual-rater scoring, Cohen's kappa, Sycophancy/Rigidity/Unsupported-Authority indices — see `simulation/METHODOLOGY.md`.
- Current gate status lives in `simulation/VERIFICATION.md`; as of 2026-08-16, unit/analyzer tests pass but legal packet sign-off, held-out rating, and formative user evaluation are still pending — don't treat this module as demo-ready without checking that file first.
- Prior scaffolding this replaced/absorbed lives read-only under `simulation/prototype/` (legacy Flutter/backend snapshots rescued from the external OneDrive prototype).

### 1c. `unity/` — 3D courtroom client for the Aim 10 hearing (Unity 6000.0.25f1)

Lahore High Court courtroom scene (`Assets/Scenes/CourtroomPrototype.unity`) that plays the hearing from the `simulation/` service (port 8100). The room, cast and set dressing are **built at runtime** by `Assets/Scripts/CourtroomBootstrap.cs` + `CourtroomSetDressing.cs`, so edits go in code, not in the scene file.

- Cast: main characters are Tripo-Studio **Humanoid** re-rigs (`Assets/Art/Characters/<Role>/<Role>Rigged.fbx`) exported from `unity/TripoInbox/download/tripo_characters.blend` by `unity/TripoInbox/tripo_export.py` (Blender CLI). Rebuild prefabs via **Nizam e Qanoon → Rebuild Courtroom Cast / Rebuild Judge Prefab**. Re-running the export rewrites textures: the advocates' black-coat recolour is re-applied automatically; the police uniform needs `TripoInbox/police_uv.py` + `police_uniform.py`. Then re-pad the textures (the Tripo atlases pack UV islands edge to edge, so faces otherwise pick up dark seams): `blender -b --python TripoInbox/dump_uvs.py -- Assets/Art/Characters <uv_dir>` then `python TripoInbox/pad_textures.py <uv_dir>` (numpy, Pillow, SciPy). `TRIPO_ROLES=Witness,...` limits an export to some roles.
- Bilingual UI: Urdu labels are pre-shaped by `unity/Tools/gen_urdu_labels.py` (generates `CourtroomUrduLabels.cs`; needs `arabic-reshaper`, `python-bidi`) and rendered with Noto Naskh Arabic (OFL). Have Urdu wording reviewed by a native speaker (the Qalb Urdu LLM was evaluated and dropped: see `ml/urdu_eval/FINDINGS.md`).
- Hearing types: the case menu switches between trial practice (witness examination) and the appeal hearing, which runs on the backend **case diary** (`simulation/service/app/diary.py`: multi-hearing memory, argument register, issue record, rule-based verdict; see `obsidian-vault/raw/Courtroom-Adjudication.md`). The Case Diary panel shows it; `NQ_UNITY_MODE` overrides the saved choice. In appeal mode **Choose Case** lists the built-in appeal and the user's practice cases (`NQ_UNITY_CASE` overrides; each case keeps its own diary).
- Tests: EditMode + PlayMode suites under `Assets/Tests`; batch runs need the editor **closed**.
- `unity/TripoInbox/upload/` and `download/` hold large exchange files and are git-ignored.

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
- `simulation/` (Aim 10): legal packet reviewer sign-off, held-out blinded rating, and the ~5-participant formative user evaluation are all pending — see `simulation/VERIFICATION.md` for the live gate list.
