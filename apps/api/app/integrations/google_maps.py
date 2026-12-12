"""Google Maps Platform helpers: geocode candidates + maps-link parsing.

Google results are used live only (per its terms); we never store them —
resolutions keep only the resolved coordinate and the NIPOST code.
"""

import re
import uuid
from dataclasses import dataclass

import httpx

GEOCODE_URL = "https://maps.googleapis.com/maps/api/geocode/json"
# Places API (New) — the legacy place/* endpoints are disabled on newer
# Google Cloud projects. All three POST except details, which is a GET.
AUTOCOMPLETE_URL = "https://places.googleapis.com/v1/places:autocomplete"
TEXT_SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"
DETAILS_URL = "https://places.googleapis.com/v1/places"
SHORT_LINK_RE = re.compile(r"https?://(maps\.app\.goo\.gl|goo\.gl/maps)/\S+")
LAT_LNG_RES = [
    re.compile(r"@(-?\d+\.\d+),(-?\d+\.\d+)"),           # …/@6.4281,3.4219,17z
    re.compile(r"[?&]q=(-?\d+\.\d+),(-?\d+\.\d+)"),       # …?q=6.4281,3.4219
    re.compile(r"!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)"),        # …!3d6.4281!4d3.4219
]


@dataclass
class Candidate:
    lat: float
    lng: float
    label: str
    source: str  # "maps_link" | "geocode" | "place"
    types: list[str] | None = None  # google result types; None = unknown
    location_type: str | None = None  # ROOFTOP | RANGE_INTERPOLATED | …


# Administrative/containment types that can never point at a building. A
# candidate typed ONLY as these ("Nigeria", "Ibadan", "Ejigbo") is too broad
# to carry a building postcode — ask for more detail instead of pending it.
COARSE_TYPES = frozenset(
    {
        "country",
        "administrative_area_level_1",
        "administrative_area_level_2",
        "administrative_area_level_3",
        "administrative_area_level_4",
        "administrative_area_level_5",
        "administrative_area_level_6",
        "administrative_area_level_7",
        "locality",
        "postal_town",
        "sublocality",
        "sublocality_level_1",
        "sublocality_level_2",
        "sublocality_level_3",
        "sublocality_level_4",
        "sublocality_level_5",
        "neighborhood",
        "colloquial_area",
        "political",
        "postal_code",
        "ward",
    }
)


def is_building_level(c: Candidate) -> bool:
    """Usable only if it names something finer than an administrative
    container — a street, premise, landmark or point. Unknown types (inline
    coordinates, stubs) are not gated."""
    if c.types is None:
        return True
    return bool(set(c.types) - COARSE_TYPES)


@dataclass
class Suggestion:
    id: str           # google place_id, or "geocode:<lat>,<lng>" fallback id
    label: str        # main text — street / place name
    secondary: str    # area / LGA / state context
    source: str       # "places" | "geocode"


async def coords_from_maps_link(link: str) -> tuple[float, float] | None:
    """Extract (lat, lng) from a Google Maps URL. Follows short links once."""
    for pattern in LAT_LNG_RES:
        if m := pattern.search(link):
            return float(m.group(1)), float(m.group(2))
    if SHORT_LINK_RE.match(link):
        async with httpx.AsyncClient(follow_redirects=True, timeout=10) as http:
            final_url = str((await http.get(link)).url)
        for pattern in LAT_LNG_RES:
            if m := pattern.search(final_url):
                return float(m.group(1)), float(m.group(2))
    return None


async def geocode_candidates(query: str, api_key: str | None) -> list[Candidate]:
    if not api_key or not query.strip():
        return []
    async with httpx.AsyncClient(timeout=10) as http:
        try:
            resp = await http.get(
                GEOCODE_URL,
                params={"key": api_key, "address": query, "components": "country:NG"},
            )
        except httpx.HTTPError:
            return []
        data = resp.json()
    if data.get("status") != "OK":
        return []
    return [
        Candidate(
            lat=r["geometry"]["location"]["lat"],
            lng=r["geometry"]["location"]["lng"],
            label=r.get("formatted_address", ""),
            source="geocode",
            types=r.get("types"),
            location_type=r.get("geometry", {}).get("location_type"),
        )
        for r in data.get("results", [])[:5]
    ]


async def places_autocomplete(
    query: str, api_key: str | None, session_token: str | None = None
) -> list[Suggestion]:
    """Places Autocomplete → dropdown picklist. Falls back to geocode when the
    Places API isn't enabled on the key. sessionToken groups a typing session
    into one billed session."""
    if not api_key or len(query.strip()) < 3:
        return []
    body: dict = {"input": query, "languageCode": "en", "regionCode": "NG"}
    if session_token:
        try:
            body["sessionToken"] = str(uuid.UUID(session_token))
        except ValueError:
            # Places API (New) requires a UUID; map any caller token onto one
            # deterministically so a typing session still bills as one.
            body["sessionToken"] = str(uuid.uuid5(uuid.NAMESPACE_URL, session_token))
    async with httpx.AsyncClient(timeout=10) as http:
        try:
            resp = await http.post(
                AUTOCOMPLETE_URL, json=body, headers={"X-Goog-Api-Key": api_key}
            )
        except httpx.HTTPError:
            resp = None
    if resp and resp.status_code == 200:
        suggestions = []
        for s in resp.json().get("suggestions", [])[:6]:
            p = s.get("placePrediction") or {}
            if not p.get("placeId"):
                continue
            fmt = p.get("structuredFormat") or {}
            label = (fmt.get("mainText") or {}).get("text") or (
                p.get("text") or {}
            ).get("text", "")
            suggestions.append(
                Suggestion(
                    id=p["placeId"],
                    label=label,
                    secondary=(fmt.get("secondaryText") or {}).get("text", ""),
                    source="places",
                )
            )
        if suggestions:
            return suggestions
    # Places API disabled / no predictions — degrade to geocode candidates,
    # but never offer container-level results ("Nigeria", "Lagos") as picks.
    candidates = [c for c in await geocode_candidates(query, api_key) if is_building_level(c)]
    return [
        Suggestion(
            id=f"geocode:{c.lat},{c.lng}",
            label=c.label.split(",")[0],
            secondary=", ".join(c.label.split(",")[1:]).strip(),
            source="geocode",
        )
        for c in candidates
    ]


ROUTES_URL = "https://routes.googleapis.com/directions/v2:computeRoutes"

_ROUTE_MODES = {
    "driving": "DRIVE",
    "walking": "WALK",
    "bicycling": "BICYCLE",
    "two_wheeler": "TWO_WHEELER",
    "transit": "TRANSIT",
}


async def compute_route(
    olat: float, olng: float, dlat: float, dlng: float, mode: str, api_key: str | None
) -> dict | None:
    """Routes API → {distance_m, duration_s, duration_in_traffic_s}. None on no
    key / service disabled / no route. `duration` is traffic-aware for DRIVE
    with TRAFFIC_AWARE routing; `static_duration` is the base time."""
    if not api_key:
        return None
    travel = _ROUTE_MODES.get(mode)
    if not travel:
        return None
    body: dict = {
        "origin": {"location": {"latLng": {"latitude": olat, "longitude": olng}}},
        "destination": {"location": {"latLng": {"latitude": dlat, "longitude": dlng}}},
        "travelMode": travel,
    }
    if travel in ("DRIVE", "TWO_WHEELER"):
        body["routingPreference"] = "TRAFFIC_AWARE"
    headers = {
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": "routes.distanceMeters,routes.duration,routes.staticDuration",
    }
    async with httpx.AsyncClient(timeout=10) as http:
        try:
            resp = await http.post(ROUTES_URL, json=body, headers=headers)
        except httpx.HTTPError:
            # Timeout / DNS / connection error — the router falls back to the
            # straight-line distance rather than 500ing.
            return None
    if resp.status_code != 200:
        return None
    try:
        data = resp.json()
        route = data["routes"][0]
        static = route.get("staticDuration")
        return {
            "distance_m": route["distanceMeters"],
            "duration_s": int(float(route["duration"].rstrip("s"))),
            "static_duration_s": int(float(static.rstrip("s"))) if static else None,
        }
    except (KeyError, IndexError, TypeError, ValueError):
        return None


async def places_text_search(query: str, api_key: str | None) -> list[Candidate]:
    """Places Text Search — POI/establishment queries ("primary health centre
    ijegun") that the address-oriented geocoder can only answer with an area
    centroid. Live lookup only."""
    if not api_key or not query.strip():
        return []
    body = {
        "textQuery": query,
        "languageCode": "en",
        "regionCode": "NG",
        "maxResultCount": 5,
    }
    headers = {
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": (
            "places.displayName,places.formattedAddress,places.location,places.types"
        ),
    }
    async with httpx.AsyncClient(timeout=10) as http:
        try:
            resp = await http.post(TEXT_SEARCH_URL, json=body, headers=headers)
        except httpx.HTTPError:
            return []
    if resp.status_code != 200:
        return []
    results = []
    for p in resp.json().get("places", [])[:5]:
        loc = p.get("location") or {}
        if "latitude" not in loc:
            continue
        parts = [
            x
            for x in ((p.get("displayName") or {}).get("text"), p.get("formattedAddress"))
            if x
        ]
        results.append(
            Candidate(
                lat=loc["latitude"],
                lng=loc["longitude"],
                label=", ".join(parts),
                source="place",
                types=p.get("types"),
            )
        )
    return results


async def reverse_geocode(lat: float, lng: float, api_key: str | None) -> str | None:
    """Human label for a point — used to name dropped pins on the explorer."""
    if not api_key:
        return None
    async with httpx.AsyncClient(timeout=10) as http:
        resp = await http.get(
            GEOCODE_URL,
            params={"key": api_key, "latlng": f"{lat},{lng}"},
        )
        data = resp.json()
    if data.get("status") != "OK" or not data.get("results"):
        return None
    return data["results"][0].get("formatted_address")


async def place_details(place_id: str, api_key: str | None) -> Candidate | None:
    if not api_key or not place_id:
        return None
    # geocode fallback ids carry coordinates inline — name them properly
    if place_id.startswith("geocode:"):
        try:
            lat, lng = (float(v) for v in place_id[8:].split(","))
        except ValueError:
            return None
        label = await reverse_geocode(lat, lng, api_key) or f"{lat},{lng}"
        return Candidate(lat=lat, lng=lng, label=label, source="geocode")
    async with httpx.AsyncClient(timeout=10) as http:
        try:
            resp = await http.get(
                f"{DETAILS_URL}/{place_id}",
                headers={
                    "X-Goog-Api-Key": api_key,
                    "X-Goog-FieldMask": "displayName,formattedAddress,location,types",
                },
            )
        except httpx.HTTPError:
            return None
    if resp.status_code != 200:
        return None
    data = resp.json()
    loc = data.get("location") or {}
    if "latitude" not in loc:
        return None
    parts = [
        x
        for x in ((data.get("displayName") or {}).get("text"), data.get("formattedAddress"))
        if x
    ]
    return Candidate(
        lat=loc["latitude"],
        lng=loc["longitude"],
        label=", ".join(parts),
        source="place",
        types=data.get("types"),
    )
