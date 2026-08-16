# Claude Workflow Skill (Nizam-e-Qanoon)
---
name: claude-workflow
user-invocable: true
description: "Repository-scoped workflow for Nizam-e-Qanoon: ingestion, indexing, RAG gating, LoRA training, and verification. Use when you want to automate or validate ingestion/indexing/training tasks."
applyTo: ""
tags:
   - claude-workflow
   - ingestion
   - indexing
   - rag
   - lora
   - verify
---

Description
-----------
This repository-scoped skill encodes the primary developer and operational workflow used in the Nizam-e-Qanoon (Claude) project. It standardizes steps for ingestion, indexing, retrieval/RAG gating, LoRA training, local dev startup, and verification checks so other agents or contributors can run repeatable, safe operations.

When To Use
-----------
- You need to ingest statutes/judgments and build retrieval indexes.
- You want to run or reproduce the zero-hallucination RAG pipeline locally.
- You need a repeatable checklist for training LoRA/QLoRA models and verifying infra.
- You want an agent to automate/guide any of the above tasks.

Triggers
--------
- `claude-workflow`
- `nizam-e-qanoon`
- `ingest-and-deploy`

Step-by-step Process
--------------------
1. Environment validation
   - Ensure `.env` values exist and secrets are not hard-coded.
   - Check Qdrant (port 6333) and Docker availability.
   - On this machine, verify `C:` disk space and `ANDROID_AVD_HOME` per README notes.

2. Prepare source documents
   - Place statutory JSONs/PDFs under `data/statutes/` and judgments under `data/judgments/`.
   - If PDFs are missing, run the documented scraper or copy official PDFs (manual step).

3. Ingest and normalize
   - Run `backend/upload_statutes.py` (or the ingestion script) to transform and store canonical documents.
   - If using Supabase: prefer direct DB connection; fallback to local Postgres when DNS/IPv4 issues occur.

4. Build BM25 index and embeddings
   - Build BM25 (project script) over the normalized chunks.
   - Generate semantic embeddings (MiniLM-L6 or configured model) and push to Qdrant.

5. Seed application DB
   - Run `backend/db/seed.py` to populate required lookup records and the append-only `citations` table.

6. Start services (dev stack)
   - Start Docker services if needed, then run `start_backend.bat` to bring up the FastAPI backend.
   - Confirm FastAPI docs at `http://localhost:8000/api/docs`.

7. Train LoRA (optional/experimental)
   - Use `ml/training/train_lora.py` with `ml/training/config.yaml` after preparing training data.
   - Training is gated: ensure dataset quality and compute budget before running.

8. Verify and test
   - Run `pytest -q` in `backend/`.
   - Use `backend/test_connection.py` to validate DB/Qdrant connectivity.
   - Confirm retrieval gating: no model output without at least one chunk >= `RELEVANCE_THRESHOLD`.

Decision Points & Branching
---------------------------
- Supabase vs local Postgres: if Supabase host DNS/IPv6 fails, switch to the local Postgres fallback (commented `DATABASE_URL` in `backend/.env`).
- Ingestion: if PDFs are unavailable, mark ingestion incomplete and record which statutory sources are missing.
- Training: skip LoRA training when compute or dataset quality are insufficient.

Quality Criteria / Completion Checks
-----------------------------------
- Zero-hallucination: every generated legal answer must include at least one retrieved chunk citation and pass `RELEVANCE_THRESHOLD` checks.
- Bilingual: every user-facing string must support English + Urdu or have a translation pipeline in place.
- Secrets: no API keys or credentials in repo files; `.env` only.
- Citations: `citations` table is append-only; new facts require new citation rows, not edits.
- Tests: `pytest` passes for backend critical paths (ingest, retrieval endpoints, auth).

Outputs Produced
----------------
- Seeded database rows and append-only citations.
- BM25 index files (location per project scripts).
- Qdrant collections with semantic embeddings.
- Trained LoRA model artifacts (if training run).

Example Agent Prompts / Usage
-----------------------------
- "Run a full ingestion and index build using `claude-workflow`." — performs steps 1–5.
- "Start dev stack and run backend tests." — runs steps 6 and 8.
- "Prepare LoRA training dataset and run a smoke-train." — runs data checks then step 7 in dry-run mode.

Ambiguities & Clarifying Questions
---------------------------------
- Which ingestion script is the canonical source of truth for BM25 preprocessing? (multiple scripts exist under `backend/services/rag/`)
- Should training runs be scheduled/queued with resource checks, or run interactively on-demand?
- Confirm whether we should support automated PDF download for pakistancode.gov.pk (currently manual per README).

Iterate
-------
1. Draft implemented (this file).
2. Ask: which specific scripts should be wired into automated flows (provide file paths if you want them automated now).
3. After confirmation, I can: create automation scripts, add a top-level `make` or `invoke` task, or wire this into a GitHub Action for reproducible runs.

Related Skills
--------------
- `supabase` — for Supabase-specific DB tasks and migrations.
- `agent-customization` — guidelines used to author this skill.

Maintenance
-----------
Keep this SKILL.md updated when ingestion scripts move, new gating rules are added, or training configs change.

Saved-By
--------
This SKILL.md was generated for the `d:/fyp` repository to capture the Claude / Nizam-e-Qanoon workflow.
