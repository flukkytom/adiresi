"""The resolve pipeline: free-form input → coordinate → NIPOST reverse → code.

    text ──→ parser (AI | heuristic) ──→ google geocode ──┐
maps_link ──→ coords_from_maps_link ────────────────────────┤→ coords ──→ nipost.reverse
    pin ─────────────────────────────────────────────────────┘                │
                                                  found → resolved            not found → pending
"""

import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.integrations import google_maps, legacy_zip, parser
from app.integrations.nipost import NipostError, NipostProtocol, ReverseResult
from app.models import CaptureSession, LandmarkEvent, PendingCode, Resolution
from app.schemas import Coordinates, ResolveRequest, ResolveResponse
from app.services import confidence

_STOPWORDS = {
    "the", "and", "for", "with", "near", "behind", "opposite", "beside",
    "after", "before", "off", "gate", "close", "road", "street", "avenue",
    "drive", "lane", "nigeria", "lagos", "abuja", "state", "phase",
}


def _significant_tokens(text: str) -> set[str]:
    return {
        t
        for t in re.findall(r"[a-z]+", text.lower())
        if len(t) >= 4 and t not in _STOPWORDS
    }


def _label_mismatch(query: str, label: str) -> bool:
    """No significant token shared between query and matched label — the
    geocoder landed somewhere unrelated to what was asked for."""
    q = _significant_tokens(query)
    return bool(q) and q.isdisjoint(_significant_tokens(label))


async def _to_coordinates(
    req: ResolveRequest, settings: Settings
) -> tuple[Coordinates | None, str, str | None, list[parser.Landmark], bool]:
    """Returns (coords, match_method, candidate_label, landmarks, precise)."""
    if req.coordinates:
        return req.coordinates, "pin", None, [], True
    if req.place_id:
        candidate = await google_maps.place_details(req.place_id, settings.google_maps_api_key)
        if candidate:
            return (
                Coordinates(lat=candidate.lat, lng=candidate.lng),
                "place",
                candidate.label,
                [],
                google_maps.is_building_level(candidate),
            )
        return None, "unknown", None, [], True
    if req.maps_link:
        coords = await google_maps.coords_from_maps_link(req.maps_link)
        if coords:
            return Coordinates(lat=coords[0], lng=coords[1]), "place", req.maps_link, [], True
        return None, "unknown", None, [], True
    if req.text:
        if link := google_maps.SHORT_LINK_RE.search(req.text):
            coords = await google_maps.coords_from_maps_link(link.group(0))
            if coords:
                return Coordinates(lat=coords[0], lng=coords[1]), "place", req.text, [], True
        parsed = await parser.parse_address(req.text, settings)
        candidates = await google_maps.geocode_candidates(
            parsed.query, settings.google_maps_api_key
        )
        best = candidates[0] if candidates else None
        # Confident-but-wrong geocodes: "Shoprite Ikeja" → Festival Mall in
        # Festac is building-level but shares no token with the query — the
        # geocoder guessed. Places does establishment lookup properly.
        untrusted = (
            best is not None
            and google_maps.is_building_level(best)
            and _label_mismatch(req.text, best.label)
        )
        if best is None or not google_maps.is_building_level(best) or untrusted:
            # POI/establishment queries ("primary health centre ijegun") don't
            # resolve through the address-oriented geocoder — try Places on the
            # raw input before settling for an area centroid.
            places = await google_maps.places_text_search(
                req.text, settings.google_maps_api_key
            )
            place = next(
                (p for p in places if google_maps.is_building_level(p)), None
            )
            if place:
                return (
                    Coordinates(lat=place.lat, lng=place.lng),
                    "place",
                    place.label,
                    parsed.landmarks,
                    True,
                )
        if best is not None:
            return (
                Coordinates(lat=best.lat, lng=best.lng),
                "text_geocode",
                best.label,
                parsed.landmarks,
                google_maps.is_building_level(best),
            )
    return None, "unknown", None, [], True


async def resolve(
    req: ResolveRequest,
    org_id: str,
    db: AsyncSession,
    settings: Settings,
    nipost: NipostProtocol,
    match_method_override: str | None = None,
    capture_session_id: str | None = None,
) -> ResolveResponse:
    raw_input = (
        req.text
        or req.maps_link
        or req.place_id
        or (f"{req.coordinates.lat},{req.coordinates.lng}" if req.coordinates else None)
    )
    # `session_token` is also what clients use for Places autocomplete billing
    # sessions — only link it when it names a real capture session, or the FK
    # on resolutions.capture_session_id turns the request into a 500.
    if capture_session_id is None and req.session_token:
        if await db.get(CaptureSession, req.session_token) is not None:
            capture_session_id = req.session_token
    resolution = Resolution(
        org_id=org_id,
        capture_session_id=capture_session_id,
        input_type=req.input_type(),
        raw_input=raw_input,
        status="failed",
    )
    db.add(resolution)
    await db.flush()

    coords, method, label, landmarks, precise = await _to_coordinates(req, settings)
    match_method = match_method_override or method
    if coords is None:
        resolution.status = "needs_pin"
        resolution.match_method = match_method
        await db.commit()
        return ResolveResponse(
            resolution_id=resolution.id,
            status="needs_pin",
            match_method=match_method,
            message="Could not locate the address from the input — ask the user to drop a pin.",
        )

    resolution.lat, resolution.lng = coords.lat, coords.lng

    if not precise:
        # The input geocoded to a container — a country, state or area with no
        # street or building granularity ("Nigeria", "Ibadan"). A pending watch
        # on a container centroid is meaningless; ask for a finer description
        # or a pin instead.
        resolution.status = "needs_pin"
        resolution.match_method = match_method
        resolution.detail = {"candidate": label, "reason": "too_broad"}
        await db.commit()
        return ResolveResponse(
            resolution_id=resolution.id,
            status="needs_pin",
            coordinates=coords,
            match_method=match_method,
            matched_label=label,
            message=(
                f"That points at {label or 'a whole area'}, not a building — "
                "add a street, estate or landmark, or drop the pin on it."
            ),
        )
    for lm in landmarks:
        db.add(
            LandmarkEvent(
                resolution_id=resolution.id,
                org_id=org_id,
                name=lm.name[:200],
                normalized=lm.name.strip().lower()[:200],
                type=lm.type,
                relation=lm.relation,
                lat=coords.lat,
                lng=coords.lng,
            )
        )

    try:
        rev = await nipost.reverse(coords.lat, coords.lng, max_distance_m=250)
    except NipostError as exc:
        resolution.status = "failed"
        await db.commit()
        return ResolveResponse(
            resolution_id=resolution.id,
            status="failed",
            match_method=match_method,
            coordinates=coords,
            matched_label=label,
            message=f"NIPOST lookup failed: {exc}",
        )

    if not rev.found:
        resolution.status = "pending"
        resolution.match_method = match_method
        resolution.detail = {"candidate": label}
        # Don't stack watch rows — the same building pended twice is one demand
        # signal. ~0.0005° ≈ 55m, tight enough that neighbours stay distinct.
        existing = await db.scalar(
            select(PendingCode.id).where(
                PendingCode.org_id == org_id,
                PendingCode.lat.between(coords.lat - 0.0005, coords.lat + 0.0005),
                PendingCode.lng.between(coords.lng - 0.0005, coords.lng + 0.0005),
            )
        )
        if existing is None:
            db.add(
                PendingCode(
                    org_id=org_id,
                    resolution_id=resolution.id,
                    lat=coords.lat,
                    lng=coords.lng,
                    next_poll_at=datetime.now(UTC)
                    + timedelta(seconds=settings.pending_poll_seconds),
                )
            )
        nearest = await _nearest_coded(nipost, coords)
        await db.commit()
        gap = (
            f"Nearest coded building is {_fmt_distance(nearest)} away. "
            if nearest is not None
            else "No coded buildings within 2km of this point. "
        )
        return ResolveResponse(
            resolution_id=resolution.id,
            status="pending",
            coordinates=coords,
            match_method=match_method,
            nearest_coded_m=nearest,
            matched_label=label,
            message=(
                "No postcode for this building yet. "
                + gap
                + "We'll keep checking and notify you if one is assigned."
            ),
        )

    legacy = legacy_zip.match_locality(label or req.text)

    conf = confidence.score(match_method, rev.distance_m, rev.confidence)
    accept = confidence.auto_accept(
        rev.confidence,
        conf,
        settings.auto_accept_grade,
        settings.auto_accept_confidence,
    )
    resolution.postcode = rev.postcode
    resolution.nipost_confidence = rev.confidence
    resolution.confidence = conf
    resolution.match_method = match_method
    resolution.detail = _detail(rev, label)
    resolution.status = "resolved" if accept else "needs_pin"
    await db.commit()

    return ResolveResponse(
        resolution_id=resolution.id,
        status=resolution.status,  # type: ignore[arg-type]
        postcode=rev.postcode,
        postcode_display=rev.display,
        legacy_postcode=legacy.code if legacy else None,
        legacy_locality=legacy.locality if legacy else None,
        coordinates=coords,
        confidence=conf,
        match_method=match_method,  # type: ignore[arg-type]
        matched_label=label,
        message=(None if accept else "Low confidence — confirm the pin on the map."),
    )


async def _nearest_coded(
    nipost: NipostProtocol, coords: Coordinates
) -> float | None:
    """Distance to the closest coded building, for honest pending responses."""
    try:
        units = await nipost.nearby(coords.lat, coords.lng, radius=2000)
    except NipostError:
        return None
    distances = [u.distance_m for u in units if u.distance_m is not None]
    return round(min(distances)) if distances else None


def _fmt_distance(m: float) -> str:
    return f"{m / 1000:.1f}km" if m >= 1000 else f"{m:.0f}m"


def _detail(rev: ReverseResult, candidate_label: str | None) -> dict:
    return {
        "nipost": {
            "distance_m": rev.distance_m,
            "confidence": rev.confidence,
            "area": rev.area,
            "district": rev.district,
            "state": rev.state,
        },
        "candidate": candidate_label,
    }
