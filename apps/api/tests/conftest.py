"""Test environment: dedicated Postgres DB + mock integrations — no external calls.

Env must be set before any `app.*` import: `app.db` builds its engine and
`get_settings()` is lru_cached at first use.
"""

import os

os.environ["DATABASE_URL"] = (
    "postgresql+asyncpg://adiresi:adiresi@localhost:55432/adiresi_test"
)
os.environ["NIPOST_MOCK"] = "true"
os.environ["SMS_PROVIDER"] = "mock"
os.environ["GOOGLE_MAPS_API_KEY"] = ""
os.environ["ANTHROPIC_API_KEY"] = ""

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.db import SessionLocal, create_all, engine
from app.deps import generate_key, hash_key
from app.main import app
from app.models import ApiKey, Org

# FK-safe delete order: children before parents
TABLES = (
    "webhook_deliveries",
    "webhook_endpoints",
    "usage_events",
    "sessions",
    "users",
    "cleanse_jobs",
    "address_watches",
    "leads",
    "landmark_events",
    "pending_codes",
    "resolutions",
    "verified_addresses",
    "capture_sessions",
    "geofence_states",
    "geofences",
    "api_keys",
    "orgs",
)


@pytest_asyncio.fixture(scope="session", autouse=True)
async def _schema():
    await create_all()
    yield
    await engine.dispose()


@pytest_asyncio.fixture(autouse=True)
async def _clean_db():
    yield
    async with SessionLocal() as db:
        for table in TABLES:
            await db.execute(text(f"DELETE FROM {table}"))
        await db.commit()


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def _make_key(admin: bool = False) -> str:
    raw = generate_key()
    async with SessionLocal() as db:
        org = Org(name="Test Org", is_admin=admin)
        db.add(org)
        await db.flush()
        db.add(ApiKey(org_id=org.id, prefix=raw[:12], key_hash=hash_key(raw)))
        await db.commit()
    return raw


@pytest_asyncio.fixture
async def api_key() -> str:
    """A valid X-API-Key for a normal org in the test DB."""
    return await _make_key()


@pytest_asyncio.fixture
async def admin_key() -> str:
    """A key for a platform-admin org (leads and other global surfaces)."""
    return await _make_key(admin=True)


@pytest_asyncio.fixture
async def auth(api_key: str) -> dict:
    return {"X-API-Key": api_key}


@pytest_asyncio.fixture
async def other_auth() -> dict:
    """A key for a second org — cross-org isolation tests."""
    return {"X-API-Key": await _make_key()}


@pytest_asyncio.fixture
async def admin_auth(admin_key: str) -> dict:
    return {"X-API-Key": admin_key}


@pytest_asyncio.fixture
async def session_creds() -> dict:
    """A dashboard session + an API key on the same org — a signed-in user's
    full identity, like a completed Google sign-in plus a minted key."""
    import secrets as _secrets
    from datetime import UTC, datetime, timedelta

    from app.models import Session, User

    raw_session = _secrets.token_urlsafe(32)
    raw_key = generate_key()
    async with SessionLocal() as db:
        org = Org(name="Session Org")
        db.add(org)
        await db.flush()
        user = User(
            google_sub="g_test_sub", email="u@test.dev", name="Test User", org_id=org.id
        )
        db.add(user)
        await db.flush()
        db.add(ApiKey(org_id=org.id, prefix=raw_key[:12], key_hash=hash_key(raw_key)))
        db.add(
            Session(
                token=raw_session,
                user_id=user.id,
                expires_at=datetime.now(UTC) + timedelta(hours=1),
            )
        )
        await db.commit()
    return {"token": raw_session, "api_key": raw_key}


@pytest_asyncio.fixture
async def bearer(session_creds: dict) -> dict:
    return {"Authorization": f"Bearer {session_creds['token']}"}
