"""Client for the NIPOST Postcode Gateway (https://docs.postcode.gov.ng/).

`NipostClient` is written against the published OpenAPI spec and works as soon
as a key is configured. `MockNipostClient` implements the same protocol with
seeded Lagos units so development never blocks on credentials.
"""

import math
from typing import Protocol

import httpx
from pydantic import BaseModel

from app.config import Settings, get_settings


class NipostError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(f"NIPOST {status} {code}: {message}")
        self.status = status
        self.code = code


class ReverseResult(BaseModel):
    found: bool
    postcode: str | None = None
    display: str | None = None
    distance_m: float | None = None
    confidence: str | None = None  # NIPOST's own high/medium/low grade
    area: str | None = None
    district: str | None = None
    state: str | None = None
    radius_m: float | None = None
    message: str | None = None


class NearbyUnit(BaseModel):
    postcode: str
    display: str | None = None
    distance_m: float | None = None
    lat: float | None = None
    lng: float | None = None


def _unit_coords(u: dict) -> tuple[float | None, float | None]:
    """Coded units may carry coordinates under different keys depending on the
    gateway version — pull out whatever position data is offered."""
    lat = u.get("lat", u.get("latitude"))
    lng = u.get("lng", u.get("longitude", u.get("lon")))
    loc = u.get("location") or u.get("coordinates")
    if lat is None and isinstance(loc, dict):
        lat = loc.get("lat", loc.get("latitude"))
        lng = loc.get("lng", loc.get("longitude"))
    return lat, lng


class LookupResult(BaseModel):
    postcode: str | None = None
    valid: bool | None = None
    raw: dict = {}


class NipostProtocol(Protocol):
    async def reverse(
        self, lat: float, lng: float, max_distance_m: float = 250
    ) -> ReverseResult: ...
    async def nearby(
        self, lat: float, lng: float, radius: float = 300
    ) -> list[NearbyUnit]: ...
    async def lookup(self, code: str, level: int = 1) -> LookupResult: ...
    async def close(self) -> None: ...


class NipostClient:
    def __init__(self, api_key: str, base_url: str = "https://api.postcode.gov.ng"):
        self._http = httpx.AsyncClient(
            base_url=base_url, headers={"X-API-Key": api_key}, timeout=15
        )

    async def _get(self, path: str, **params) -> dict:
        try:
            resp = await self._http.get(
                path, params={k: v for k, v in params.items() if v is not None}
            )
        except httpx.HTTPError as exc:
            raise NipostError(0, "network", f"Gateway unreachable: {exc}") from exc
        if resp.status_code != 200:
            code, message = "unknown", resp.text[:200]
            try:
                err = resp.json().get("error", {})
                code, message = err.get("code", code), err.get("message", message)
            except ValueError:
                pass
            raise NipostError(resp.status_code, code, message)
        return resp.json().get("data", {})

    async def reverse(self, lat: float, lng: float, max_distance_m: float = 250) -> ReverseResult:
        data = await self._get(
            "/v1/search/reverse", lat=lat, lng=lng, max_distance_m=max_distance_m
        )
        unit = data.get("unit") or {}
        return ReverseResult(
            found=data.get("found", False),
            postcode=unit.get("postcode"),
            display=unit.get("display"),
            distance_m=unit.get("distance_m"),
            confidence=unit.get("confidence"),
            area=data.get("area"),
            district=data.get("district"),
            state=data.get("state"),
            radius_m=data.get("radius_m"),
            message=data.get("message"),
        )

    async def nearby(self, lat: float, lng: float, radius: float = 300) -> list[NearbyUnit]:
        data = await self._get("/v1/search/nearby", lat=lat, lng=lng, radius=radius)
        results = (
            data if isinstance(data, list) else data.get("results") or data.get("units") or []
        )
        return [
            NearbyUnit(
                postcode=u.get("postcode") or u.get("code", ""),
                display=u.get("display"),
                distance_m=u.get("distance_m"),
                lat=_unit_coords(u)[0],
                lng=_unit_coords(u)[1],
            )
            for u in results
        ]

    async def lookup(self, code: str, level: int = 1) -> LookupResult:
        data = await self._get("/v1/lookup", code=code, level=level)
        if not isinstance(data, dict):
            data = {"results": data}
        return LookupResult(postcode=data.get("postcode"), valid=data.get("valid"), raw=data)

    async def close(self) -> None:
        await self._http.aclose()


# --- Mock implementation -------------------------------------------------

def _haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


# Synthetic units around Lagos landmarks (VI, Ikoyi, Yaba, Lekki, Ikeja).
SEED_UNITS: list[tuple[float, float, str]] = [
    (6.4281, 3.4219, "LA-11-W06-TC-10"),  # Victoria Island
    (6.4340, 3.4176, "LA-11-W06-TC-11"),
    (6.4518, 3.4383, "LA-11-X12-KK-02"),  # Ikoyi
    (6.5095, 3.3796, "LA-11-Y04-AB-07"),  # Yaba
    (6.4474, 3.4723, "LA-11-L20-EF-05"),  # Lekki Phase 1
    (6.6018, 3.3515, "LA-11-I33-HJ-09"),  # Ikeja
    (6.4550, 3.3841, "LA-11-M15-PQ-03"),  # Lagos Island
    (6.5244, 3.3792, "LA-11-U34-ZR-63"),  # Surulere
]


class MockNipostClient:
    """Same protocol as NipostClient, backed by SEED_UNITS."""

    async def reverse(self, lat: float, lng: float, max_distance_m: float = 250) -> ReverseResult:
        radius = min(max_distance_m, 250)
        best = min(
            ((u, _haversine_m(lat, lng, u[0], u[1])) for u in SEED_UNITS),
            key=lambda t: t[1],
            default=None,
        )
        if best is None or best[1] > radius:
            return ReverseResult(found=False, radius_m=radius, message="No unit within range")
        (_, _, code), dist = best
        return ReverseResult(
            found=True,
            postcode=code,
            display=code.replace("-", " "),
            distance_m=round(dist, 1),
            confidence="high" if dist < 25 else "medium" if dist < 100 else "low",
            area=code.rsplit("-", 1)[0],
            district=code.rsplit("-", 2)[0],
            state=code.split("-", 1)[0],
            radius_m=radius,
        )

    async def nearby(self, lat: float, lng: float, radius: float = 300) -> list[NearbyUnit]:
        units = [
            (
                NearbyUnit(
                    postcode=c,
                    display=c.replace("-", " "),
                    distance_m=round(d, 1),
                    lat=ulat,
                    lng=ulng,
                ),
                d,
            )
            for (ulat, ulng, c) in SEED_UNITS
            for d in [_haversine_m(lat, lng, ulat, ulng)]
            if d <= radius
        ]
        units.sort(key=lambda t: t[1])
        return [u for u, _ in units]

    async def lookup(self, code: str, level: int = 1) -> LookupResult:
        canonical = code.replace(" ", "-").upper()
        valid = canonical in {u[2] for u in SEED_UNITS}
        return LookupResult(
            postcode=canonical, valid=valid, raw={"postcode": canonical, "valid": valid}
        )

    async def close(self) -> None:
        return None


def get_nipost(settings: Settings | None = None) -> NipostProtocol:
    settings = settings or get_settings()
    if settings.nipost_mock or not settings.nipost_api_key:
        return MockNipostClient()
    return NipostClient(settings.nipost_api_key, settings.nipost_base_url)
