"""MCP server — Adiresi tools for AI agents, over streamable HTTP.

Mounted at /mcp on the FastAPI app. Auth is the same X-API-Key contract as
the REST API; the key is pulled from the ASGI scope into a contextvar by
the wrapper below, then validated per tool call (with the same daily-quota
check as require_org). Tools call the same services the routers use.
"""

from __future__ import annotations

import asyncio
import contextvars
import re
from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from sqlalchemy import delete, func, select

from app.config import get_settings
from app.db import SessionLocal
from app.deps import hash_key
from app.integrations import get_nipost, google_maps, legacy_zip
from app.integrations import sms as sms_integration
from app.models import (
    AddressWatch,
    ApiKey,
    CaptureSession,
    Geofence,
    GeofenceState,
    Org,
    UsageEvent,
    VerifiedAddress,
)
from app.routers import validate as validate_routes
from app.schemas import Coordinates, ResolveRequest
from app.services import events, resolver
from app.services.queries import log_lookup
from app.utils import haversine_m, normalize_handle

_api_key: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "adiresi_mcp_key", default=None
)


def stash_key(request) -> None:
    """Capture the caller's API key for tool handlers (called from middleware)."""
    key = request.headers.get("x-api-key", "").strip()
    if not key:
        auth = request.headers.get("authorization", "")
        if auth.lower().startswith("bearer "):
            key = auth[7:].strip()
    _api_key.set(key or None)


async def _org() -> tuple[str, str]:
    """Validate the key from the request context. Returns (org_id, key_hash)."""
    raw = _api_key.get()
    if not raw:
        raise ToolError(
            "Missing API key — send your Adiresi key in the X-API-Key header "
            "(or Authorization: Bearer <key>)"
        )
    kh = hash_key(raw)
    async with SessionLocal() as db:
        key = (
            await db.execute(
                select(ApiKey).where(
                    ApiKey.key_hash == kh, ApiKey.revoked_at.is_(None)
                )
            )
        ).scalar_one_or_none()
        if key is None:
            raise ToolError("Invalid Adiresi API key")
        if key.daily_limit:
            today = datetime.now(UTC).replace(
                hour=0, minute=0, second=0, microsecond=0
            )
            calls = (
                await db.execute(
                    select(func.count(UsageEvent.id)).where(
                        UsageEvent.ident == kh, UsageEvent.created_at >= today
                    )
                )
            ).scalar_one()
            if calls >= key.daily_limit:
                raise ToolError(
                    f"Daily quota reached ({key.daily_limit} calls) — "
                    "resets at midnight UTC"
                )
        org = await db.get(Org, key.org_id)
        if org is None:
            raise ToolError("Invalid Adiresi API key")
        return org.id, kh


async def _meter(kh: str, tool: str) -> None:
    """One UsageEvent per tool call — same metering as the REST API."""
    try:
        async with SessionLocal() as db:
            db.add(
                UsageEvent(
                    ident=kh, endpoint=f"mcp/{tool}", method="MCP", status=200
                )
            )
            await db.commit()
    except Exception:  # noqa: BLE001 — metering must never break a tool call
        pass


_STATES = {
    "AB": "Abia", "AD": "Adamawa", "AK": "Akwa Ibom", "AN": "Anambra",
    "BA": "Bauchi", "BY": "Bayelsa", "BN": "Benue", "BR": "Borno",
    "CR": "Cross River", "DT": "Delta", "EB": "Ebonyi", "ED": "Edo",
    "EK": "Ekiti", "EN": "Enugu", "FC": "FCT Abuja", "GB": "Gombe",
    "IM": "Imo", "JI": "Jigawa", "KD": "Kaduna", "KN": "Kano",
    "KT": "Katsina", "KB": "Kebbi", "KG": "Kogi", "KW": "Kwara",
    "LA": "Lagos", "NS": "Nasarawa", "NI": "Niger", "OG": "Ogun",
    "OD": "Ondo", "OS": "Osun", "OY": "Oyo", "PL": "Plateau",
    "RV": "Rivers", "SK": "Sokoto", "TR": "Taraba", "YB": "Yobe",
    "ZF": "Zamfara",
}

mcp = MCPServer(
    name="adiresi",
    title="Adiresi",
    instructions=(
        "Nigerian address tools: resolve everyday address descriptions into "
        "official NIPOST building postcodes, search places, look codes up, "
        "create capture links or watches for buildings not yet coded, reuse "
        "verified addresses, compute distances, geofence assets and validate "
        "phone numbers and emails."
    ),
)


@mcp.tool()
async def resolve_address(
    text: str | None = None,
    maps_link: str | None = None,
    place_id: str | None = None,
    lat: float | None = None,
    lng: float | None = None,
    customer_ref: str | None = None,
) -> dict:
    """Resolve a Nigerian address to its official NIPOST building postcode.

    Provide ONE input: free-form text ("opposite Mobil, after the second
    gate, Basorun Ibadan"), a Google Maps link, a Google place_id, or a
    lat/lng pin. Returns status (resolved / pending / needs_pin / failed),
    the 11-character postcode, coordinates and a confidence score.
    """
    org_id, kh = await _org()
    coords = (
        Coordinates(lat=lat, lng=lng) if lat is not None and lng is not None else None
    )
    if not (text or maps_link or place_id or coords):
        raise ToolError("Provide text, maps_link, place_id, or lat+lng")
    settings = get_settings()
    nipost = get_nipost(settings)
    try:
        async with SessionLocal() as db:
            result = await resolver.resolve(
                ResolveRequest(
                    text=text,
                    maps_link=maps_link,
                    place_id=place_id,
                    coordinates=coords,
                    customer_ref=customer_ref,
                ),
                org_id,
                db,
                settings,
                nipost,
            )
    finally:
        await nipost.close()
    await _meter(kh, "resolve_address")
    return result.model_dump()


@mcp.tool()
async def suggest_addresses(q: str) -> list[dict]:
    """Typeahead address suggestions for a partial Nigerian address query."""
    _, kh = await _org()
    items = await google_maps.places_autocomplete(q, get_settings().google_maps_api_key)
    await _meter(kh, "suggest_addresses")
    return [
        {"id": s.id, "label": s.label, "secondary": s.secondary} for s in items
    ]


@mcp.tool()
async def search_places(q: str) -> list[dict]:
    """Find Nigerian places matching a query.

    Returns up to 3 labelled candidates with coordinates.
    """
    _, kh = await _org()
    cands = await google_maps.geocode_candidates(q, get_settings().google_maps_api_key)
    await _meter(kh, "search_places")
    return [{"label": c.label, "lat": c.lat, "lng": c.lng} for c in cands[:3]]


@mcp.tool()
async def reverse_geocode(lat: float, lng: float) -> dict:
    """Human-readable place label for coordinates (e.g. '39 Akinwunmi St, Yaba')."""
    _, kh = await _org()
    label = await google_maps.reverse_geocode(
        lat, lng, get_settings().google_maps_api_key
    )
    await _meter(kh, "reverse_geocode")
    return {"lat": lat, "lng": lng, "label": label}


@mcp.tool()
async def nearby_postcodes(
    lat: float, lng: float, radius_m: int = 500
) -> dict:
    """List NIPOST-coded buildings within radius_m (50-2000) of a point.

    Returns postcodes and distances — NIPOST does not publish per-building
    names or coordinates for nearby units.
    """
    _, kh = await _org()
    radius_m = max(50, min(2000, radius_m))
    nipost = get_nipost(get_settings())
    try:
        units = await nipost.nearby(lat, lng, radius=radius_m)
    finally:
        await nipost.close()
    await _meter(kh, "nearby_postcodes")
    return {
        "lat": lat,
        "lng": lng,
        "radius_m": radius_m,
        "units": [
            {
                "postcode": u.postcode,
                "postcode_display": u.display,
                "distance_m": u.distance_m,
            }
            for u in units
        ],
    }


@mcp.tool()
async def lookup_postcode(code: str) -> dict:
    """Validate a NIPOST digital postcode (e.g. 'LA-15-A09-CG-02' or 'LA 15 A09 CG 02').

    Also recognises legacy 6-digit zip codes and explains what they covered.
    """
    _, kh = await _org()
    nipost = get_nipost(get_settings())
    try:
        result = await nipost.lookup(code)
    finally:
        await nipost.close()
    canonical = (result.postcode or code).replace(" ", "-").upper()
    if result.valid:
        await _meter(kh, "lookup_postcode")
        return {
            "code": canonical,
            "valid": True,
            "message": f"{canonical} is a valid NIPOST digital postcode.",
            "decoded": _decode(canonical),
        }
    legacy = legacy_zip.lookup_by_zip(code)
    if legacy:
        await _meter(kh, "lookup_postcode")
        return {
            "code": code,
            "valid": False,
            "legacy": True,
            "message": (
                f"{code} is a legacy postal code for {legacy.locality}, "
                f"{legacy.lga} LGA, {legacy.state}. Buildings inside it carry "
                "11-character digital postcodes now."
            ),
        }
    raise ToolError(f"{canonical} is not a known postcode")


@mcp.tool()
async def explain_postcode(code: str) -> dict:
    """Decode the segments of an 11-char NIPOST postcode.

    State, LGA, district, cluster and building unit, in readable form.
    """
    _, kh = await _org()
    decoded = _decode(code)
    if decoded is None:
        raise ToolError(f"{code} doesn't look like a NIPOST digital postcode")
    await _meter(kh, "explain_postcode")
    return decoded


@mcp.tool()
async def lookup_legacy_zip(code: str) -> dict:
    """Look up a legacy 6-digit Nigerian postal code (e.g. '100001', '240001')."""
    _, kh = await _org()
    legacy = legacy_zip.lookup_by_zip(code)
    await _meter(kh, "lookup_legacy_zip")
    if legacy is None:
        return {
            "code": code,
            "found": False,
            "message": "Not in the verified legacy index yet.",
        }
    return {
        "code": legacy.code,
        "found": True,
        "locality": legacy.locality,
        "lga": legacy.lga,
        "state": legacy.state,
        "facility": legacy.facility,
        "message": (
            f"{code} was a post-office catchment code for {legacy.locality}. "
            "Buildings inside it each carry their own 11-character postcode now."
        ),
    }


@mcp.tool()
async def create_capture_link(
    customer_ref: str | None = None,
    ttl_hours: int = 72,
    send_via: str = "link",
    phone: str | None = None,
    business_name: str | None = None,
) -> dict:
    """Create a pin-confirm capture link for a customer outside your app.

    The customer opens the link, confirms their building on a map, and you
    get the resolved postcode. send_via='sms' delivers the link by SMS and
    requires phone (E.164 or Nigerian format).
    """
    org_id, kh = await _org()
    if send_via == "sms" and not phone:
        raise ToolError("phone is required when send_via='sms'")
    if send_via not in ("link", "sms"):
        raise ToolError("send_via must be 'link' or 'sms'")
    settings = get_settings()
    token = token_urlsafe(24)
    ttl_hours = max(1, min(24 * 30, ttl_hours))
    expires = datetime.now(UTC) + timedelta(hours=ttl_hours)
    url = f"{settings.capture_base_url}/capture/{token}"
    async with SessionLocal() as db:
        db.add(
            CaptureSession(
                token=token,
                org_id=org_id,
                customer_ref=customer_ref,
                delivery=send_via,
                contact=phone,
                expires_at=expires,
            )
        )
        await db.commit()
    if send_via == "sms":
        client = sms_integration.get_sms(settings)
        try:
            await client.send(
                phone or "", sms_integration.capture_message(url, business_name)
            )
        except sms_integration.SmsError as exc:
            raise ToolError(f"SMS delivery failed: {exc}") from exc
        finally:
            await client.close()
    await _meter(kh, "create_capture_link")
    return {
        "token": token,
        "url": url,
        "qr_url": f"{settings.base_url}/v1/capture/{token}/qr.png",
        "delivery": send_via,
        "expires_at": expires.isoformat(),
    }


@mcp.tool()
async def get_capture_status(token: str) -> dict:
    """Check a capture link: pending, confirmed (with postcode), or expired."""
    _, kh = await _org()
    async with SessionLocal() as db:
        session = await db.get(CaptureSession, token)
        if session is None:
            raise ToolError("Unknown capture token")
        if session.expires_at and session.expires_at < datetime.now(UTC):
            session.status = "expired"
            await db.commit()
        await _meter(kh, "get_capture_status")
        return {
            "token": token,
            "status": session.status,
            "postcode": session.postcode,
            "coordinates": (
                {"lat": session.lat, "lng": session.lng} if session.lat else None
            ),
        }


@mcp.tool()
async def watch_building(lat: float, lng: float, phone: str) -> dict:
    """Watch a building that has no postcode yet — notify the contact if a code is assigned.

    `phone` accepts an email address too — delivery routes by contact shape.

    If a code already exists, returns it immediately instead.
    """
    _, kh = await _org()
    nipost = get_nipost(get_settings())
    try:
        rev = await nipost.reverse(lat, lng, max_distance_m=250)
    finally:
        await nipost.close()
    if rev.found:
        await _meter(kh, "watch_building")
        return {
            "status": "resolved",
            "postcode": rev.postcode,
            "postcode_display": rev.display,
            "message": "This building already has a postcode.",
        }
    async with SessionLocal() as db:
        watch = AddressWatch(
            lat=lat,
            lng=lng,
            contact=phone,
            next_poll_at=datetime.now(UTC)
            + timedelta(seconds=get_settings().pending_poll_seconds),
        )
        db.add(watch)
        await db.commit()
        wid = watch.id
    await _meter(kh, "watch_building")
    return {
        "status": "watching",
        "watch_id": wid,
        "message": "No postcode yet — we'll text the contact when one is assigned.",
    }


@mcp.tool()
async def vault_lookup(handle: str) -> dict:
    """Has this customer already pin-confirmed an address with you?

    handle is the customer's phone or email (any format — it is normalised).
    Returns the stored postcode and confirmed coordinates, so you can skip
    the capture flow for returning customers.
    """
    org_id, kh = await _org()
    h = normalize_handle(handle)
    async with SessionLocal() as db:
        row = (
            await db.execute(
                select(VerifiedAddress).where(
                    VerifiedAddress.org_id == org_id, VerifiedAddress.handle == h
                )
            )
        ).scalar_one_or_none()
    await _meter(kh, "vault_lookup")
    if row is None:
        return {"found": False, "handle": h}
    return {
        "found": True,
        "postcode": row.postcode,
        "coordinates": {"lat": row.lat, "lng": row.lng},
        "handle": h,
        "confirmed_at": row.confirmed_at.isoformat() if row.confirmed_at else None,
        "source": row.source,
    }


@mcp.tool()
async def distance(
    from_lat: float,
    from_lng: float,
    to_lat: float,
    to_lng: float,
    mode: str = "driving",
) -> dict:
    """Road distance and ETA between two points.

    mode: driving (traffic-aware), two_wheeler, walking, bicycling or transit.
    Falls back to straight-line distance when routing is unavailable.
    """
    _, kh = await _org()
    modes = {"driving", "walking", "bicycling", "two_wheeler", "transit"}
    if mode not in modes:
        raise ToolError(f"mode must be one of {sorted(modes)}")
    r = await google_maps.compute_route(
        from_lat, from_lng, to_lat, to_lng, mode, get_settings().google_maps_api_key
    )
    await _meter(kh, "distance")
    if r is None:
        return {
            "mode": mode,
            "distance_m": int(haversine_m(from_lat, from_lng, to_lat, to_lng)),
            "duration_s": None,
            "fallback": "straight_line",
        }
    return {"mode": mode, **r}


@mcp.tool()
async def create_geofence(name: str, lat: float, lng: float, radius_m: int) -> dict:
    """Register a circular geofence — a depot, a customer's confirmed pin, a market.

    Enter/exit transitions on later pings emit geofence.enter / geofence.exit
    webhooks to your registered endpoints.
    """
    org_id, kh = await _org()
    radius_m = max(10, min(50_000, radius_m))
    async with SessionLocal() as db:
        f = Geofence(org_id=org_id, name=name, lat=lat, lng=lng, radius_m=radius_m)
        db.add(f)
        await db.commit()
        await db.refresh(f)
        fid, created = f.id, f.created_at
    await _meter(kh, "create_geofence")
    return {
        "id": fid,
        "name": name,
        "lat": lat,
        "lng": lng,
        "radius_m": radius_m,
        "created_at": created.isoformat() if created else None,
    }


@mcp.tool()
async def list_geofences() -> list[dict]:
    """List your organisation's geofences."""
    org_id, kh = await _org()
    async with SessionLocal() as db:
        rows = (
            (
                await db.execute(
                    select(Geofence)
                    .where(Geofence.org_id == org_id)
                    .order_by(Geofence.created_at.desc())
                )
            )
            .scalars()
            .all()
        )
    await _meter(kh, "list_geofences")
    return [
        {
            "id": f.id,
            "name": f.name,
            "lat": f.lat,
            "lng": f.lng,
            "radius_m": f.radius_m,
            "created_at": f.created_at.isoformat() if f.created_at else None,
        }
        for f in rows
    ]


@mcp.tool()
async def delete_geofence(fence_id: str) -> dict:
    """Delete a geofence and its tracked asset states."""
    org_id, kh = await _org()
    async with SessionLocal() as db:
        f = (
            await db.execute(
                select(Geofence).where(
                    Geofence.id == fence_id, Geofence.org_id == org_id
                )
            )
        ).scalar_one_or_none()
        if f is None:
            raise ToolError("Fence not found")
        await db.execute(
            delete(GeofenceState).where(GeofenceState.fence_id == f.id)
        )
        await db.delete(f)
        await db.commit()
    await _meter(kh, "delete_geofence")
    return {"deleted": True, "fence_id": fence_id}


@mcp.tool()
async def ping_geofences(asset_id: str, lat: float, lng: float) -> dict:
    """Report an asset's position — evaluates it against every fence you own.

    Enter/exit transitions fire geofence.enter / geofence.exit webhooks;
    steady-state pings are silent. Proof of delivery is the rider's device
    crossing the customer's confirmed radius.
    """
    org_id, kh = await _org()
    settings = get_settings()
    results = []
    async with SessionLocal() as db:
        fences = (
            (await db.execute(select(Geofence).where(Geofence.org_id == org_id)))
            .scalars()
            .all()
        )
        for f in fences:
            dist = haversine_m(lat, lng, f.lat, f.lng)
            inside = dist <= f.radius_m
            state = (
                await db.execute(
                    select(GeofenceState).where(
                        GeofenceState.fence_id == f.id,
                        GeofenceState.asset_id == asset_id,
                    )
                )
            ).scalar_one_or_none()
            transition = None
            if state is None:
                db.add(
                    GeofenceState(
                        fence_id=f.id,
                        asset_id=asset_id,
                        inside=inside,
                        lat=lat,
                        lng=lng,
                    )
                )
                if inside:
                    transition = "enter"
            else:
                state.lat = lat
                state.lng = lng
                if state.inside != inside:
                    transition = "enter" if inside else "exit"
                    state.inside = inside
            results.append(
                {
                    "fence_id": f.id,
                    "name": f.name,
                    "inside": inside,
                    "distance_m": int(dist),
                    "transition": transition,
                }
            )
            if transition:
                await events.emit(
                    db,
                    settings,
                    org_id,
                    f"geofence.{transition}",
                    {
                        "fence_id": f.id,
                        "fence_name": f.name,
                        "asset_id": asset_id,
                        "lat": lat,
                        "lng": lng,
                    },
                )
        await db.commit()
    await _meter(kh, "ping_geofences")
    return {"asset_id": asset_id, "fences": results}


@mcp.tool()
async def validate_phone(number: str) -> dict:
    """Validate a Nigerian phone number — normalises to +234 and detects the
    carrier (MTN, Airtel, Glo, 9mobile, ntel). Accepts 0803…, +234803… and
    234803… formats."""
    org_id, kh = await _org()
    digits = re.sub(r"\D", "", number)
    if digits.startswith("234") and len(digits) == 13:
        national = digits[3:]
    elif digits.startswith("0") and len(digits) == 11:
        national = digits[1:]
    elif len(digits) == 10:
        national = digits
    else:
        national = ""
    valid = bool(re.fullmatch(r"[789]\d{9}", national))
    carrier = validate_routes._PREFIX_TO_CARRIER.get(national[:3]) if valid else None
    await log_lookup(
        "validate_phone", number, org_id=org_id,
        result=carrier or ("valid" if valid else "invalid"),
    )
    await _meter(kh, "validate_phone")
    return {
        "valid": valid,
        "normalized": f"+234{national}" if valid else None,
        "carrier": carrier,
        "line_type": "mobile" if valid else None,
    }


@mcp.tool()
async def validate_email(address: str) -> dict:
    """Validate an email address — syntax check plus a live MX record lookup."""
    org_id, kh = await _org()
    result = await asyncio.to_thread(validate_routes._check_email, address)
    await log_lookup(
        "validate_email", address, org_id=org_id,
        result="valid" if result.valid else "invalid",
    )
    await _meter(kh, "validate_email")
    return result.model_dump()


def _decode(code: str) -> dict | None:
    seg = re.split(r"[\s\-]+", code.strip().upper())
    if len(seg) < 5 or len(seg[0]) != 2:
        return None
    state, lga, district, cluster, unit = seg[:5]
    return {
        "code": "-".join(seg[:5]),
        "state": _STATES.get(state, state),
        "state_code": state,
        "lga_code": lga,
        "district_code": district,
        "cluster_code": cluster,
        "unit": unit,
        "readable": (
            f"{_STATES.get(state, 'Nigeria')} · LGA {lga} · district "
            f"{district} · cluster {cluster} · building {unit}"
        ),
    }


def routes() -> list:
    """The streamable-HTTP route(s), registered directly at /mcp — no mount,
    no redirect dance. Session manager must run inside the app lifespan."""
    app = mcp.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
        # Any Host is fine — auth is the X-API-Key contract, and the app sits
        # behind CloudFront + custom domains whose hosts legitimately vary.
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=False
        ),
    )
    return list(app.routes)
