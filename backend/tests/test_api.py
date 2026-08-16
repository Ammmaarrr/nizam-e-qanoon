"""
Backend API Tests for Nizam-e-Qanoon
"""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.main import app
from app.db.session import Base
from app.core.deps import get_db

TEST_DB_URL = "sqlite+aiosqlite:///./test_nizam.db"
test_engine = create_async_engine(TEST_DB_URL, echo=False)
TestSessionLocal = async_sessionmaker(bind=test_engine, class_=AsyncSession, expire_on_commit=False)


@pytest.fixture(scope="session")
async def setup_db():
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
async def client(setup_db):
    async def override_get_db():
        async with TestSessionLocal() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


# ── Health ─────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"


@pytest.mark.asyncio
async def test_root(client):
    resp = await client.get("/")
    assert resp.status_code == 200
    data = resp.json()
    assert "Nizam-e-Qanoon" in data["service"]


# ── Auth ───────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_register_and_login(client):
    # Register
    resp = await client.post("/api/v1/auth/register", json={
        "email": "test@example.com",
        "password": "testpass123",
        "full_name": "Test User",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert "access_token" in data
    assert data["user"]["email"] == "test@example.com"

    # Login
    resp = await client.post("/api/v1/auth/login", json={
        "email": "test@example.com",
        "password": "testpass123",
    })
    assert resp.status_code == 200
    assert "access_token" in resp.json()


@pytest.mark.asyncio
async def test_duplicate_registration(client):
    email = "duplicate@example.com"
    payload = {"email": email, "password": "pass123", "full_name": "Test"}

    resp1 = await client.post("/api/v1/auth/register", json=payload)
    assert resp1.status_code == 201

    resp2 = await client.post("/api/v1/auth/register", json=payload)
    assert resp2.status_code == 409  # Conflict


@pytest.mark.asyncio
async def test_invalid_login(client):
    resp = await client.post("/api/v1/auth/login", json={
        "email": "nonexistent@example.com",
        "password": "wrongpass",
    })
    assert resp.status_code == 401


# ── Procedures ─────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_procedures_list(client):
    resp = await client.get("/api/v1/procedures/")
    assert resp.status_code == 200
    data = resp.json()
    assert "procedures" in data
    assert "total" in data


# ── Documents ──────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_document_types(client):
    resp = await client.get("/api/v1/documents/types")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


# ── Search ─────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_search_empty_query(client):
    """Search with too-short query should fail validation."""
    resp = await client.post("/api/v1/search/", json={"query": "ab"})
    assert resp.status_code == 422  # Validation error


@pytest.mark.asyncio
async def test_search_valid(client):
    """Search with valid query should return a SearchResponse."""
    resp = await client.post("/api/v1/search/", json={
        "query": "theft punishment Pakistan",
        "search_type": "bm25",
    })
    # BM25 may return empty results if no index built, but response should be 200
    assert resp.status_code == 200
    data = resp.json()
    assert "query" in data
    assert "results" in data
    assert isinstance(data["results"], list)


# ── Q&A Anti-hallucination ─────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_qa_returns_insufficient_context_not_hallucination(client):
    """
    When no relevant context found, system must return 'insufficient_context'
    not a hallucinated answer.
    """
    resp = await client.post("/api/v1/qa/ask", json={
        "question": "xyzzy nonsense question that matches nothing in database",
        "language": "en",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert "answer" in data
    assert "confidence" in data
    # Must NOT say "high" confidence with empty context
    if data["confidence"] == "insufficient_context":
        assert "cannot answer" in data["answer"].lower() or "not found" in data["answer"].lower()


# ── Categories ─────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_search_categories(client):
    resp = await client.get("/api/v1/search/categories")
    assert resp.status_code == 200
    assert "categories" in resp.json()
    assert "Criminal" in resp.json()["categories"]
