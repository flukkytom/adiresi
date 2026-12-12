"""Public geo explorer — what's coded around a point, and what a code points at.

Google place search + NIPOST nearby/lookup. Public and rate-limited; every
call spends upstream credits so quotas apply via middleware.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db import get_db
from app.deps import require_org
from app.integrations import get_nipost, google_maps, legacy_zip
from app.models import Org
from app.services.queries import log_lookup
from app.utils import haversine_m

router = APIRouter(prefix="/v1/geo", tags=["geo"])

_DISTANCE_MODES = {"driving", "walking", "bicycling", "two_wheeler", "transit"}


def _parse_ll(raw: str, name: str) -> tuple[float, float]:
    try:
        a, b = raw.split(",")
        lat, lng = float(a), float(b)
    except ValueError:
        raise HTTPException(422, f"'{name}' must be 'lat,lng'") from None
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise HTTPException(422, f"'{name}' out of range")
    return lat, lng


class GeoPlace(BaseModel):
    label: str
    lat: float
    lng: float


class GeoSearchResponse(BaseModel):
    results: list[GeoPlace]


class NearbyUnitResponse(BaseModel):
    postcode: str
    postcode_display: str | None
    distance_m: float | None
    lat: float | None = None
    lng: float | None = None
    legacy_postcode: str | None = None


class GeoNearbyResponse(BaseModel):
    lat: float
    lng: float
    radius_m: int
    units: list[NearbyUnitResponse]


class GeoLookupResponse(BaseModel):
    code: str
    valid: bool
    message: str


@router.get("/search", response_model=GeoSearchResponse)
async def geo_search(
    q: str = Query(min_length=3, max_length=300),
    settings: Settings = Depends(get_settings),
) -> GeoSearchResponse:
    candidates = await google_maps.geocode_candidates(q, settings.google_maps_api_key)
    await log_lookup("geo_search", q, result=candidates[0].label if candidates else None)
    return GeoSearchResponse(
        results=[GeoPlace(label=c.label, lat=c.lat, lng=c.lng) for c in candidates[:3]]
    )


@router.get("/nearby", response_model=GeoNearbyResponse)
async def geo_nearby(
    lat: float = Query(ge=-90, le=90),
    lng: float = Query(ge=-180, le=180),
    radius: int = Query(default=500, ge=50, le=2000),
    settings: Settings = Depends(get_settings),
) -> GeoNearbyResponse:
    nipost = get_nipost(settings)
    try:
        units = await nipost.nearby(lat, lng, radius=radius)
    finally:
        await nipost.close()
    await log_lookup("geo_nearby", f"{lat},{lng}", result=str(len(units)))
    return GeoNearbyResponse(
        lat=lat,
        lng=lng,
        radius_m=radius,
        units=[
            NearbyUnitResponse(
                postcode=u.postcode,
                postcode_display=u.display,
                distance_m=u.distance_m,
                lat=u.lat,
                lng=u.lng,
                legacy_postcode=None,  # nearby units carry no label to match against
            )
            for u in units
        ],
    )


class GeoReverseResponse(BaseModel):
    lat: float
    lng: float
    label: str | None


@router.get("/reverse", response_model=GeoReverseResponse)
async def geo_reverse(
    lat: float = Query(ge=-90, le=90),
    lng: float = Query(ge=-180, le=180),
    settings: Settings = Depends(get_settings),
) -> GeoReverseResponse:
    label = await google_maps.reverse_geocode(lat, lng, settings.google_maps_api_key)
    await log_lookup("geo_reverse", f"{lat},{lng}", result=label)
    return GeoReverseResponse(lat=lat, lng=lng, label=label)


class GeoDistanceResponse(BaseModel):
    mode: str
    distance_m: int | None
    duration_s: int | None
    static_duration_s: int | None = None
    fallback: str | None = None


@router.get("/distance", response_model=GeoDistanceResponse)
async def geo_distance(
    from_: str = Query(alias="from"),
    to: str = Query(),
    mode: str = Query(default="driving"),
    org: Org = Depends(require_org),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> GeoDistanceResponse:
    """Road distance + ETA between two points. Driving includes live traffic.
    Straight-line fallback when the matrix is unavailable. Key-gated — every
    call spends Google credits."""
    if mode not in _DISTANCE_MODES:
        raise HTTPException(422, f"mode must be one of {sorted(_DISTANCE_MODES)}")
    olat, olng = _parse_ll(from_, "from")
    dlat, dlng = _parse_ll(to, "to")
    r = await google_maps.compute_route(
        olat, olng, dlat, dlng, mode, settings.google_maps_api_key
    )
    await log_lookup("geo_distance", f"{from_}>{to}", org_id=org.id, result=mode)
    if r is None:
        return GeoDistanceResponse(
            mode=mode,
            distance_m=int(haversine_m(olat, olng, dlat, dlng)),
            duration_s=None,
            fallback="straight_line",
        )
    return GeoDistanceResponse(mode=mode, **r)


@router.get("/lookup/{code}", response_model=GeoLookupResponse)
async def geo_lookup(
    code: str, settings: Settings = Depends(get_settings)
) -> GeoLookupResponse:
    nipost = get_nipost(settings)
    try:
        result = await nipost.lookup(code)
    finally:
        await nipost.close()
    canonical = (result.postcode or code).replace(" ", "-").upper()
    await log_lookup("geo_lookup", code, result="valid" if result.valid else "miss")
    if result.valid:
        return GeoLookupResponse(
            code=canonical,
            valid=True,
            message=f"{canonical} is a valid NIPOST digital postcode.",
        )
    # Fall back to the legacy index — maybe they typed an old zip
    legacy = legacy_zip.lookup_by_zip(code)
    if legacy:
        raise HTTPException(
            422,
            f"{code} is a legacy postal code for {legacy.locality}. "
            "Buildings inside it have 11-character postcodes now.",
        )
    raise HTTPException(404, f"{canonical} is not a known postcode.")
