"""The vault: one pin-confirmed address per org + customer handle, reused on
every later order so the customer never re-confirms."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CaptureSession, VerifiedAddress
from app.utils import normalize_handle


async def record_confirmed(
    db: AsyncSession, session: CaptureSession, postcode: str, lat: float, lng: float
) -> None:
    """Mark a capture session confirmed and upsert its vault entry. Flushes,
    does not commit — the caller owns the transaction."""
    session.status = "confirmed"
    session.postcode = postcode
    session.lat, session.lng = lat, lng

    handle = normalize_handle(session.contact or session.customer_ref or "")
    if not handle:
        return
    existing = (
        await db.execute(
            select(VerifiedAddress).where(
                VerifiedAddress.org_id == session.org_id,
                VerifiedAddress.handle == handle,
            )
        )
    ).scalar_one_or_none()
    if existing:
        existing.postcode = postcode
        existing.lat, existing.lng = lat, lng
        existing.capture_token = session.token
        existing.customer_ref = session.customer_ref
    else:
        db.add(
            VerifiedAddress(
                org_id=session.org_id,
                handle=handle,
                postcode=postcode,
                lat=lat,
                lng=lng,
                capture_token=session.token,
                customer_ref=session.customer_ref,
            )
        )
    await db.flush()
