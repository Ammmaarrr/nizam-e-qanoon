"""
Nizam-e-Qanoon - Pakistan's First Intelligent Legal Infrastructure
FastAPI Backend - Main Application Entry Point
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware

from app.core.config import settings
from app.core.logging import setup_logging
from app.db.session import init_db
from app.api.routes import (
    auth,
    search,
    qa,
    documents,
    citations,
    procedures,
    translate,
    admin,
)


setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: startup and shutdown logic."""
    await init_db()
    yield
    # Cleanup on shutdown


app = FastAPI(
    title="Nizam-e-Qanoon API",
    description="Pakistan's First Intelligent Legal Infrastructure — RAG-powered bilingual legal assistant",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    lifespan=lifespan,
)

# ── Middleware ──────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ─────────────────────────────────────────────────────────────────
app.include_router(auth.router,       prefix="/api/v1/auth",       tags=["Authentication"])
app.include_router(search.router,     prefix="/api/v1/search",     tags=["Search"])
app.include_router(qa.router,         prefix="/api/v1/qa",         tags=["Legal Q&A"])
app.include_router(documents.router,  prefix="/api/v1/documents",  tags=["Document Generation"])
app.include_router(citations.router,  prefix="/api/v1/citations",  tags=["Citation Graph"])
app.include_router(procedures.router, prefix="/api/v1/procedures", tags=["Procedural Guidance"])
app.include_router(translate.router,  prefix="/api/v1/translate",  tags=["Translation"])
app.include_router(admin.router,      prefix="/api/v1/admin",      tags=["Admin"])


@app.get("/", tags=["Health"])
async def root():
    return {
        "service": "Nizam-e-Qanoon API",
        "version": "1.0.0",
        "status": "operational",
        "description": "Pakistan's First Intelligent Legal Infrastructure",
    }


@app.get("/health", tags=["Health"])
async def health_check():
    return {"status": "healthy"}
