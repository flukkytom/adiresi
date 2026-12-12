"""Google sign-in for the dashboard: OAuth code flow → one-time exchange → session."""

import secrets
import time
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Security
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db import get_db
from app.deps import bearer, require_user
from app.models import Org, Session, User

router = APIRouter(prefix="/v1/auth", tags=["auth"])

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"

# One-time exchange codes — 60s TTL, single use. Process-local on purpose:
# the deployment runs ONE uvicorn worker per container. With `--workers N`
# the callback that mints a code and the
# `/exchange` call that redeems it can land on different processes and sign-in
# fails with 401 — `main.lifespan` logs a warning when it detects that. Move
# these to a table (or Redis) before ever enabling multiple workers.
_exchange_codes: dict[str, tuple[str, float]] = {}


class ExchangeRequest(BaseModel):
    code: str


@router.get("/google")
async def google_login(settings: Settings = Depends(get_settings)) -> RedirectResponse:
    if not settings.google_client_id:
        raise HTTPException(503, "Google sign-in is not configured yet")
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_oauth_redirect,
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "online",
    }
    return RedirectResponse(f"{GOOGLE_AUTH_URL}?{urlencode(params)}")


@router.get("/google/callback")
async def google_callback(
    code: str | None = None,
    error: str | None = None,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RedirectResponse:
    if error or not code:
        raise HTTPException(400, f"Google sign-in failed: {error or 'missing code'}")
    if not (settings.google_client_id and settings.google_client_secret):
        raise HTTPException(503, "Google sign-in is not configured yet")

    async with httpx.AsyncClient(timeout=15) as http:
        token_resp = await http.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "redirect_uri": settings.google_oauth_redirect,
                "grant_type": "authorization_code",
            },
        )
        if token_resp.status_code != 200:
            raise HTTPException(502, "Google token exchange failed")
        access_token = token_resp.json().get("access_token")
        info_resp = await http.get(
            GOOGLE_USERINFO_URL, headers={"Authorization": f"Bearer {access_token}"}
        )
        if info_resp.status_code != 200:
            raise HTTPException(502, "Google profile lookup failed")
    info = info_resp.json()
    sub = info.get("sub")
    email = (info.get("email") or "").lower()
    if not sub or not email:
        raise HTTPException(502, "Google profile was missing an id or email")

    user = (
        await db.execute(select(User).where(User.google_sub == sub))
    ).scalar_one_or_none()
    if user is None:
        # First sign-in: an org per user, named for them until they rename it.
        org = Org(name=info.get("name") or email.split("@")[0])
        db.add(org)
        await db.flush()
        user = User(
            google_sub=sub,
            email=email,
            name=info.get("name"),
            avatar_url=info.get("picture"),
            org_id=org.id,
        )
        db.add(user)
    else:
        user.name = info.get("name") or user.name
        user.avatar_url = info.get("picture") or user.avatar_url
    await db.commit()

    exchange = secrets.token_urlsafe(24)
    _exchange_codes[exchange] = (user.id, time.monotonic() + 60)
    return RedirectResponse(
        f"{settings.console_url}/#/auth?code={exchange}", status_code=302
    )


@router.post("/exchange")
async def exchange(code_req: ExchangeRequest, db: AsyncSession = Depends(get_db)) -> dict:
    hit = _exchange_codes.pop(code_req.code, None)
    if hit is None or hit[1] < time.monotonic():
        raise HTTPException(401, "Invalid or expired sign-in code")
    user = await db.get(User, hit[0])
    if user is None:
        raise HTTPException(401, "Invalid sign-in code")
    settings = get_settings()
    session = Session(
        token=secrets.token_urlsafe(32),
        user_id=user.id,
        expires_at=datetime.now(UTC) + timedelta(hours=settings.session_ttl_hours),
    )
    db.add(session)
    await db.commit()
    return {
        "session_token": session.token,
        "user": {"email": user.email, "name": user.name, "avatar_url": user.avatar_url},
    }


@router.get("/me")
async def me(user: User = Depends(require_user), db: AsyncSession = Depends(get_db)) -> dict:
    org = await db.get(Org, user.org_id)
    return {
        "email": user.email,
        "name": user.name,
        "avatar_url": user.avatar_url,
        "org_id": user.org_id,
        "is_admin": bool(org and org.is_admin),
    }


@router.post("/logout", status_code=204)
async def logout(
    creds=Security(bearer),
    db: AsyncSession = Depends(get_db),
) -> None:
    if creds and (session := await db.get(Session, creds.credentials)):
        await db.delete(session)
        await db.commit()
