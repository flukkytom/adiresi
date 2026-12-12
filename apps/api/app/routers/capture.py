import io
import secrets
from datetime import UTC, datetime, timedelta

import segno
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db import get_db
from app.deps import require_org
from app.integrations import get_nipost
from app.integrations import sms as sms_integration
from app.models import CaptureSession, Org
from app.schemas import (
    CaptureConfirmRequest,
    CaptureCreateRequest,
    CaptureCreateResponse,
    CapturePublicResponse,
    Coordinates,
    ResolveRequest,
)
from app.services import events, resolver, vault

router = APIRouter(prefix="/v1/capture", tags=["capture"])


@router.post("", response_model=CaptureCreateResponse)
async def create_capture(
    req: CaptureCreateRequest,
    org: Org = Depends(require_org),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CaptureCreateResponse:
    if req.send_via == "sms" and not req.phone:
        raise HTTPException(422, "phone is required when send_via=sms")

    token = secrets.token_urlsafe(24)
    expires = datetime.now(UTC) + timedelta(hours=req.ttl_hours)
    url = f"{settings.capture_base_url}/capture/{token}"
    session = CaptureSession(
        token=token,
        org_id=org.id,
        customer_ref=req.customer_ref,
        delivery=req.send_via,
        contact=req.phone,
        expires_at=expires,
    )
    db.add(session)
    await db.commit()

    delivery = req.send_via
    delivery_error = None
    if req.send_via == "sms":
        client = sms_integration.get_sms(settings)
        try:
            await client.send(
                req.phone or "", sms_integration.capture_message(url, req.business_name)
            )
        except sms_integration.SmsError as exc:
            # The link is still deliverable — degrade instead of orphaning
            # a session behind a 502.
            delivery = "link"
            delivery_error = f"SMS delivery failed: {exc}"
            session.delivery = "link"
            await db.commit()
        finally:
            await client.close()

    return CaptureCreateResponse(
        token=token,
        url=url,
        qr_url=f"{settings.base_url}/v1/capture/{token}/qr.png",
        delivery=delivery,
        expires_at=expires.isoformat(),
        delivery_error=delivery_error,
    )


async def _load_session(token: str, db: AsyncSession) -> CaptureSession:
    session = await db.get(CaptureSession, token)
    if session is None:
        raise HTTPException(404, "Unknown capture token")
    if session.expires_at and session.expires_at < datetime.now(UTC):
        session.status = "expired"
        await db.commit()
        raise HTTPException(410, "Capture link expired")
    return session


@router.get("/{token}/qr.png")
async def capture_qr(token: str, db: AsyncSession = Depends(get_db)) -> Response:
    """QR of the capture link — for on-site capture (agent's screen, printed notes)."""
    session = await _load_session(token, db)
    settings = get_settings()
    buf = io.BytesIO()
    segno.make(f"{settings.capture_base_url}/capture/{session.token}").save(
        buf, kind="png", scale=6, border=2
    )
    return Response(content=buf.getvalue(), media_type="image/png")


@router.get("/{token}", response_model=CapturePublicResponse)
async def get_capture(token: str, db: AsyncSession = Depends(get_db)) -> CapturePublicResponse:
    session = await _load_session(token, db)
    return CapturePublicResponse(
        token=token,
        status=session.status,
        postcode=session.postcode,
        coordinates=Coordinates(lat=session.lat, lng=session.lng) if session.lat else None,
    )


@router.post("/{token}/confirm", response_model=CapturePublicResponse)
async def confirm_capture(
    token: str,
    req: CaptureConfirmRequest,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CapturePublicResponse:
    session = await _load_session(token, db)
    if session.status == "confirmed":
        return CapturePublicResponse(
            token=token,
            status="confirmed",
            postcode=session.postcode,
            coordinates=Coordinates(lat=session.lat, lng=session.lng) if session.lat else None,
        )

    nipost = get_nipost(settings)
    try:
        result = await resolver.resolve(
            ResolveRequest(coordinates=req.coordinates),
            session.org_id,
            db,
            settings,
            nipost,
            match_method_override="pin_confirm",
            capture_session_id=session.token,
        )
    finally:
        await nipost.close()

    session.lat, session.lng = req.coordinates.lat, req.coordinates.lng
    if result.postcode:
        await vault.record_confirmed(
            db, session, result.postcode, req.coordinates.lat, req.coordinates.lng
        )
        await db.commit()

        await events.emit(
            db,
            settings,
            session.org_id,
            "resolution.completed",
            {
                "capture_token": token,
                "customer_ref": session.customer_ref,
                "postcode": result.postcode,
                "coordinates": {"lat": req.coordinates.lat, "lng": req.coordinates.lng},
                "confidence": result.confidence,
            },
        )
        await db.commit()
    else:
        await db.commit()

    return CapturePublicResponse(
        token=token,
        status=session.status,
        postcode=session.postcode,
        coordinates=Coordinates(lat=session.lat, lng=session.lng),
    )
