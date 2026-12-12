from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db import get_db
from app.integrations import get_nipost
from app.models import AddressWatch
from app.schemas import WatchRequest, WatchResponse

router = APIRouter(prefix="/v1", tags=["watch"])


@router.post("/watch", response_model=WatchResponse, status_code=201)
async def create_watch(
    req: WatchRequest,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> WatchResponse:
    """Consumer 'tell me when this building gets a postcode' — public, rate-limited."""
    if req.website:  # honeypot
        return WatchResponse(status="watching", message="We'll let you know.")

    nipost = get_nipost(settings)
    try:
        rev = await nipost.reverse(req.coordinates.lat, req.coordinates.lng, max_distance_m=250)
    finally:
        await nipost.close()

    if rev.found:
        return WatchResponse(
            status="resolved",
            postcode=rev.postcode,
            postcode_display=rev.display,
            message="This building already has a postcode.",
        )

    # Same contact watching a nearby point already counts — don't stack watches.
    existing = (
        (
            await db.execute(
                select(AddressWatch).where(
                    AddressWatch.status == "watching",
                    AddressWatch.contact == req.contact,
                    func.abs(AddressWatch.lat - req.coordinates.lat) < 0.001,
                    func.abs(AddressWatch.lng - req.coordinates.lng) < 0.001,
                )
            )
        )
        .scalars()
        .first()
    )
    if existing:
        return WatchResponse(
            status="watching",
            watch_id=existing.id,
            message="Already watching this area — we'll let you know if a code is assigned.",
        )

    watch = AddressWatch(
        lat=req.coordinates.lat,
        lng=req.coordinates.lng,
        contact=req.contact,
        next_poll_at=datetime.now(UTC) + timedelta(seconds=settings.pending_poll_seconds),
    )
    db.add(watch)
    await db.commit()
    return WatchResponse(
        status="watching",
        watch_id=watch.id,
        message=(
            "No postcode yet — we're watching it, and we'll let you know if a code is assigned."
        ),
    )
