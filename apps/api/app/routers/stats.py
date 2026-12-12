"""Usage analytics: per-org dashboard data + the public call counter."""

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import require_user
from app.models import (
    AddressWatch,
    ApiKey,
    CaptureSession,
    CleanseJob,
    Lead,
    PendingCode,
    Resolution,
    UsageEvent,
    User,
)

router = APIRouter(prefix="/v1", tags=["usage"])


class EndpointCount(BaseModel):
    endpoint: str
    count: int


class DayCount(BaseModel):
    day: str
    count: int


class UsageResponse(BaseModel):
    days: int
    total_calls: int
    by_endpoint: list[EndpointCount]
    by_day: list[DayCount]


class PublicStats(BaseModel):
    total_calls: int
    calls_today: int


@router.get("/usage", response_model=UsageResponse)
async def usage(
    user: User = Depends(require_user),
    db: AsyncSession = Depends(get_db),
    days: int = 30,
) -> UsageResponse:
    """Dashboard usage — session-authed, aggregated across the org's keys."""
    days = min(max(days, 1), 90)
    since = datetime.now(UTC) - timedelta(days=days)
    hashes = [
        k.key_hash
        for k in (
            await db.execute(select(ApiKey).where(ApiKey.org_id == user.org_id))
        )
        .scalars()
        .all()
    ]
    if not hashes:
        return UsageResponse(days=days, total_calls=0, by_endpoint=[], by_day=[])

    base = select(UsageEvent).where(
        UsageEvent.ident.in_(hashes), UsageEvent.created_at >= since
    )
    total = (
        await db.execute(select(func.count()).select_from(base.subquery()))
    ).scalar_one()

    by_endpoint = [
        EndpointCount(endpoint=ep, count=n)
        for ep, n in (
            await db.execute(
                select(UsageEvent.endpoint, func.count())
                .where(UsageEvent.ident.in_(hashes), UsageEvent.created_at >= since)
                .group_by(UsageEvent.endpoint)
                .order_by(func.count().desc())
            )
        ).all()
    ]

    day_col = func.date_trunc("day", UsageEvent.created_at)
    by_day_rows = (
        await db.execute(
            select(day_col.label("day"), func.count())
            .where(UsageEvent.ident.in_(hashes), UsageEvent.created_at >= since)
            .group_by("day")
            .order_by("day")
        )
    ).all()
    return UsageResponse(
        days=days,
        total_calls=total,
        by_endpoint=by_endpoint,
        by_day=[DayCount(day=d.date().isoformat(), count=n) for d, n in by_day_rows],
    )


@router.get("/stats/public", response_model=PublicStats)
async def public_stats(db: AsyncSession = Depends(get_db)) -> PublicStats:
    """Every call we've served — bootstrapped with the work done pre-instrumentation."""

    async def _count(model) -> int:
        return (await db.execute(select(func.count()).select_from(model))).scalar_one()

    events = await _count(UsageEvent)
    historical = sum(
        [
            await _count(Resolution),
            await _count(CaptureSession),
            await _count(AddressWatch),
            await _count(PendingCode),
            await _count(Lead),
            await _count(CleanseJob),
        ]
    )
    today = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    calls_today = (
        await db.execute(
            select(func.count(UsageEvent.id)).where(UsageEvent.created_at >= today)
        )
    ).scalar_one()
    return PublicStats(total_calls=events + historical, calls_today=calls_today)
