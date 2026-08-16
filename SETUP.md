# Nizam-e-Qanoon — Complete Setup Guide

## Project Structure

```
fyp/
├── backend/                  # FastAPI Python backend
│   ├── app/
│   │   ├── main.py           # App entry point
│   │   ├── core/             # Config, security, deps
│   │   ├── api/routes/       # All API endpoints
│   │   ├── models/           # SQLAlchemy DB models
│   │   ├── schemas/          # Pydantic schemas
│   │   ├── db/               # CRUD, session, seed
│   │   └── services/
│   │       ├── rag/          # BM25 + Semantic + Cross-Encoder + LLM
│   │       ├── translation/  # NLLB-200 Urdu↔English
│   │       ├── document_factory/  # LaTeX PDF generation
│   │       ├── citation_graph/    # PostgreSQL knowledge graph
│   │       ├── scraper/      # Pakistan Code + official sources
│   │       ├── ocr/          # Tesseract + UTRNet
│   │       └── security/     # PII anonymization
│   ├── supabase/
│   │   └── schema.sql        # Supabase PostgreSQL schema + RLS
│   ├── tests/                # Pytest tests
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example
├── mobile/                   # Flutter mobile app (Android + iOS)
│   ├── lib/
│   │   ├── main.dart
│   │   ├── core/             # API client, router, theme, constants
│   │   ├── data/             # Repositories, models
│   │   └── presentation/
│   │       ├── screens/      # Home, Search, Q&A, Documents, Procedures, Auth
│   │       ├── widgets/
│   │       └── providers/    # Riverpod state
│   └── pubspec.yaml
├── ml/
│   ├── training/
│   │   ├── train_lora.py     # LoRA fine-tuning pipeline
│   │   └── config.yaml       # Training hyperparameters
│   └── models/               # Saved model checkpoints
├── data/
│   ├── statutes/             # Downloaded statute PDFs/text files
│   ├── judgments/            # Downloaded judgment files
│   ├── templates/latex/      # LaTeX document templates
│   └── bm25_index/           # BM25 search index
├── .github/workflows/
│   └── ci.yml                # GitHub Actions CI/CD
└── docker-compose.yml        # Qdrant + Backend containers
```

---

## Step 1: Prerequisites

Install these tools:
- Python 3.11+ — https://python.org
- Flutter SDK — https://flutter.dev/docs/get-started/install
- Docker Desktop — https://docker.com/products/docker-desktop
- Git — https://git-scm.com
- MiKTeX (for LaTeX/PDF generation) — https://miktex.org/download
- Tesseract OCR — https://github.com/UB-Mannheim/tesseract/wiki

---

## Step 2: Supabase Database Setup  ✅ ALREADY DONE

Your Supabase project is already configured:
- **Project ID:** `iitzwsblkntwtcflqcap`
- **API URL:** `https://iitzwsblkntwtcflqcap.supabase.co`
- **Schema:** Already applied (schema.sql was run)
- **Credentials:** Already saved in `backend/.env`

If you need to re-run the schema (e.g., after a reset):
→ Supabase Dashboard → SQL Editor → paste `backend/supabase/schema.sql` → Run

---

## Step 3: Backend Setup  ✅ .env ALREADY CONFIGURED

```bash
# Option A — Double-click the startup script (easiest):
start_backend.bat

# Option B — Manual steps:
cd backend
python -m venv venv
venv\Scripts\activate

pip install -r requirements.txt
python -m spacy download en_core_web_sm

# Test Supabase connection first:
python test_connection.py

# Start Qdrant (vector database) via Docker:
docker run -d -p 6333:6333 --name nizam_qdrant qdrant/qdrant

# Seed the database:
python -m app.db.seed

# Start the backend:
uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/api/docs

---

## Step 4: Load Official Statute Data

**IMPORTANT: Use only verified official law books — no scraping!**

1. Download statute PDFs from https://www.pakistancode.gov.pk/english/
2. Place in `data/statutes/` folder
3. Load into database:
   ```bash
   python -m app.services.scraper.official_sources --load
   ```
4. Build search indexes:
   ```bash
   # Via API (admin token required):
   curl -X POST http://localhost:8000/api/v1/admin/index/statutes \
     -H "Authorization: Bearer YOUR_ADMIN_TOKEN"
   ```

Priority statutes to load first:
- Constitution of Pakistan 1973
- Pakistan Penal Code 1860
- Criminal Procedure Code 1898
- Civil Procedure Code 1908
- Qanun-e-Shahadat 1984 (Evidence Act)
- Transfer of Property Act 1882
- Contract Act 1872
- Muslim Family Laws Ordinance 1961

---

## Step 5: Train the LoRA Legal AI Model

```bash
# Prepare training data from loaded statutes
python ml/training/train_lora.py --prepare-data-only

# Train LoRA model (requires 16GB+ VRAM GPU)
python ml/training/train_lora.py --config ml/training/config.yaml

# Model will be saved to ml/models/nizam_llm/
```

Training takes ~4-8 hours on RTX 3090/4090.
The system works without the fine-tuned model (uses context-only mode),
but accuracy is lower.

---

## Step 6: Flutter Mobile App

```bash
cd mobile

# Install dependencies
flutter pub get

# Run on Android emulator
flutter run

# Build release APK
flutter build apk --release
```

**Note:** Change `apiBaseUrl` in `lib/core/constants/app_constants.dart`
to your backend URL before building for production.

---

## Step 7: Run Tests

```bash
cd backend
python -m pytest tests/ -v
```

---

## Architecture Summary

```
Flutter App (Android/iOS)
        │
        ▼ HTTPS
FastAPI Backend
        │
   ┌────┼────┐
   │    │    │
   ▼    ▼    ▼
Supabase  Qdrant  LoRA LLM
(PostgreSQL) (Vectors) (Legal AI)
        │
        ▼
RAG Pipeline:
  1. CLIR: Urdu → English (NLLB-200)
  2. BM25 lexical search
  3. Semantic search (Sentence-Transformers)
  4. Merge + deduplicate
  5. Cross-Encoder reranking (anti-hallucination gate)
  6. LLM generation ONLY from retrieved context
  7. Translation back to Urdu if needed
```

**Zero Hallucination Guarantee:**
If no statute/judgment scores above the relevance threshold,
the system returns "insufficient context" — never guesses or fabricates.

---

## Official Government Portal URLs (Hardcoded)

These are never AI-generated — always verified official links:
- Pakistan Code: https://www.pakistancode.gov.pk
- Pakistan Citizen Portal: https://citizenportal.gov.pk
- NADRA: https://nadra.gov.pk
- FBR: https://fbr.gov.pk
- SECP: https://secp.gov.pk
- Supreme Court: https://www.supremecourt.gov.pk
- Lahore High Court: https://lhc.gov.pk
- Sindh High Court: https://shc.gov.pk
- Punjab Land Records: https://plra.punjab.gov.pk
