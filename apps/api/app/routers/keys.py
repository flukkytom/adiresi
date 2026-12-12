"""Self-serve API keys — session-authed (dashboard), never key-authed."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db import get_db
from app.deps import generate_key, hash_key, require_user
from app.models import ApiKey, User

router = APIRouter(prefix="/v1/keys", tags=["keys"])


class KeyCreateRequest(BaseModel):
    label: str = Field(default="default", max_length=100)


def _summary(key: ApiKey) -> dict:
    return {
        "id": key.id,
        "label": key.label,
        "prefix": key.prefix,
        "live": key.live,
        "daily_limit": key.daily_limit,
        "created_at": key.created_at.isoformat() if key.created_at else None,
        "revoked": key.revoked_at is not None,
    }


@router.get("")
async def list_keys(
    user: User = Depends(require_user), db: AsyncSession = Depends(get_db)
) -> list[dict]:
    keys = (
        (
            await db.execute(
                select(ApiKey)
                .where(ApiKey.org_id == user.org_id)
                .order_by(ApiKey.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return [_summary(k) for k in keys]


@router.post("", status_code=201)
async def create_key(
    req: KeyCreateRequest,
    user: User = Depends(require_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Raw key returned once — we only store the hash."""
    active = (
        (
            await db.execute(
                select(ApiKey).where(
                    ApiKey.org_id == user.org_id, ApiKey.revoked_at.is_(None)
                )
            )
        )
        .scalars()
        .all()
    )
    if len(active) >= settings.max_keys_per_org:
        raise HTTPException(
            409,
            f"Max {settings.max_keys_per_org} active keys — revoke one first",
        )
    raw = generate_key()
    key = ApiKey(
        org_id=user.org_id, label=req.label, prefix=raw[:16], key_hash=hash_key(raw)
    )
    db.add(key)
    await db.commit()
    return {**_summary(key), "key": raw}


@router.delete("/{key_id}", status_code=204)
async def revoke_key(
    key_id: str, user: User = Depends(require_user), db: AsyncSession = Depends(get_db)
) -> None:
    key = await db.get(ApiKey, key_id)
    if key is None or key.org_id != user.org_id or key.revoked_at is not None:
        raise HTTPException(404, "Unknown key")
    key.revoked_at = datetime.now(UTC)
    await db.commit()
