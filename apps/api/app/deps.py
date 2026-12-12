import hashlib
import secrets
from datetime import UTC, datetime

from fastapi import Depends, HTTPException, Security
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import ApiKey, Org, Session, UsageEvent, User

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)
bearer = HTTPBearer(auto_error=False)


def hash_key(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def generate_key() -> str:
    return f"adr_{secrets.token_urlsafe(24)}"


async def require_org(
    raw_key: str | None = Security(api_key_header), db: AsyncSession = Depends(get_db)
) -> Org:
    if not raw_key:
        raise HTTPException(401, "Missing X-API-Key header")
    key_hash = hash_key(raw_key)
    key = (
        await db.execute(
            select(ApiKey).where(ApiKey.key_hash == key_hash, ApiKey.revoked_at.is_(None))
        )
    ).scalar_one_or_none()
    if key is None:
        raise HTTPException(401, "Invalid API key")
    if key.daily_limit:
        today = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        calls_today = (
            await db.execute(
                select(func.count(UsageEvent.id)).where(
                    UsageEvent.ident == key_hash, UsageEvent.created_at >= today
                )
            )
        ).scalar_one()
        if calls_today >= key.daily_limit:
            raise HTTPException(
                429, f"Daily quota reached ({key.daily_limit} calls) — resets at midnight UTC"
            )
    org = await db.get(Org, key.org_id)
    if org is None:
        raise HTTPException(401, "Invalid API key")
    return org


async def require_user(
    creds: HTTPAuthorizationCredentials | None = Security(bearer),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Dashboard session auth — `Authorization: Bearer <session token>`."""
    if creds is None:
        raise HTTPException(401, "Sign in first")
    session = await db.get(Session, creds.credentials)
    if session is None or session.expires_at < datetime.now(UTC):
        raise HTTPException(401, "Session expired — sign in again")
    user = await db.get(User, session.user_id)
    if user is None:
        raise HTTPException(401, "Session expired — sign in again")
    return user

