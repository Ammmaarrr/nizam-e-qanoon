"""
Application configuration — reads from environment variables / .env file.
Supabase project: iitzwsblkntwtcflqcap
"""

from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── App ─────────────────────────────────────────────────────────────────
    APP_NAME: str = "Nizam-e-Qanoon"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    ENVIRONMENT: str = "development"

    # ── Security ────────────────────────────────────────────────────────────
    SECRET_KEY: str = "0d7f661152d3460288fed60a3e765a0a7f44536185e5048a4503152d1ac1c8e8"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24        # 24 hours
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    ALGORITHM: str = "HS256"

    # ── Supabase ──────────────────────────────────────────────────────────────
    # Project ID: iitzwsblkntwtcflqcap
    SUPABASE_URL: str = "https://iitzwsblkntwtcflqcap.supabase.co"
    SUPABASE_ANON_KEY: str = ""
    SUPABASE_SERVICE_KEY: str = ""

    # ── Database (Supabase PostgreSQL) ────────────────────────────────────────
    # Direct connection host: db.iitzwsblkntwtcflqcap.supabase.co:5432
    # Session pooler host:    aws-0-ap-southeast-1.pooler.supabase.com:5432
    # Pooler user format:     postgres.iitzwsblkntwtcflqcap
    DATABASE_URL: str = "postgresql+asyncpg://postgres:j%2F6%239adwdP9Et3%2B@db.iitzwsblkntwtcflqcap.supabase.co:5432/postgres"
    DATABASE_POOL_SIZE: int = 10
    DATABASE_MAX_OVERFLOW: int = 20

    # ── Qdrant ───────────────────────────────────────────────────────────────
    QDRANT_URL: str = "http://localhost:6333"
    QDRANT_API_KEY: str = ""
    QDRANT_STATUTES_COLLECTION: str = "statutes"
    QDRANT_JUDGMENTS_COLLECTION: str = "judgments"
    QDRANT_PROCEDURES_COLLECTION: str = "procedures"
    VECTOR_DIMENSION: int = 384

    # ── AI / ML ──────────────────────────────────────────────────────────────
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    RERANKER_MODEL: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    LLM_MODEL_PATH: str = "./ml/models/nizam_llm"
    LLM_MAX_NEW_TOKENS: int = 1024
    LLM_TEMPERATURE: float = 0.1
    RELEVANCE_THRESHOLD: float = 0.5

    # ── Translation ──────────────────────────────────────────────────────────
    TRANSLATION_MODEL: str = "facebook/nllb-200-distilled-600M"
    SOURCE_LANG_URDU: str = "urd_Arab"
    TARGET_LANG_ENGLISH: str = "eng_Latn"

    # ── BM25 ─────────────────────────────────────────────────────────────────
    BM25_INDEX_PATH: str = "./data/bm25_index"
    BM25_TOP_K: int = 20
    SEMANTIC_TOP_K: int = 20
    RERANK_TOP_K: int = 5

    # ── Document Generation ───────────────────────────────────────────────────
    LATEX_TEMPLATES_DIR: str = "./data/templates/latex"
    PDF_OUTPUT_DIR: str = "./data/generated_pdfs"
    PDFLATEX_PATH: str = "pdflatex"

    # ── Scraping ──────────────────────────────────────────────────────────────
    PAKISTAN_CODE_BASE_URL: str = "https://www.pakistancode.gov.pk"
    SCRAPE_DELAY_SECONDS: float = 2.0

    # ── CORS ─────────────────────────────────────────────────────────────────
    ALLOWED_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:8080",
        "http://localhost:50505",  # Flutter web (Chrome)
        "http://localhost:50000",  # Flutter web alternate
        "http://localhost:5500",   # Flutter web alternate
        "http://10.0.2.2:8000",   # Android emulator → host
        "http://127.0.0.1:8000",
    ]

    # ── Redis (optional caching) ──────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379"
    CACHE_TTL_SECONDS: int = 3600


settings = Settings()
