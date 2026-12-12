from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class Coordinates(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


class ResolveRequest(BaseModel):
    """One of text / maps_link / place_id / coordinates must be provided."""

    text: str | None = Field(default=None, max_length=2000)
    maps_link: str | None = Field(default=None, max_length=2000)
    place_id: str | None = Field(default=None, max_length=300)
    coordinates: Coordinates | None = None
    session_token: str | None = None
    customer_ref: str | None = None

    def input_type(self) -> str:
        if self.coordinates:
            return "pin"
        if self.place_id:
            return "place"
        if self.maps_link:
            return "maps_link"
        return "text"


class SuggestionItem(BaseModel):
    id: str
    label: str
    secondary: str = ""
    source: str = "places"


class SuggestResponse(BaseModel):
    suggestions: list[SuggestionItem]


MatchMethod = Literal["pin_confirm", "pin", "place", "text_geocode", "unknown"]
ResolutionStatus = Literal["resolved", "needs_pin", "pending", "failed"]


class ResolveResponse(BaseModel):
    resolution_id: str
    status: ResolutionStatus
    postcode: str | None = None
    postcode_display: str | None = None
    legacy_postcode: str | None = None
    legacy_locality: str | None = None
    coordinates: Coordinates | None = None
    confidence: float | None = None
    match_method: MatchMethod = "unknown"
    nearest_coded_m: float | None = None
    matched_label: str | None = None
    message: str | None = None


class CaptureCreateRequest(BaseModel):
    customer_ref: str | None = None
    ttl_hours: int = Field(default=72, ge=1, le=24 * 30)
    send_via: Literal["link", "sms"] = "link"
    phone: str | None = Field(default=None, max_length=20)
    business_name: str | None = Field(default=None, max_length=100)


class CaptureCreateResponse(BaseModel):
    token: str
    url: str
    qr_url: str
    delivery: str
    expires_at: str
    delivery_error: str | None = None


class CapturePublicResponse(BaseModel):
    token: str
    status: str
    postcode: str | None = None
    coordinates: Coordinates | None = None


class CaptureConfirmRequest(BaseModel):
    coordinates: Coordinates


class EarlyAccessRequest(BaseModel):
    email: str = Field(max_length=320, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    company: str | None = Field(default=None, max_length=200)
    use_case: str | None = Field(default=None, max_length=2000)
    website: str | None = Field(default=None, max_length=200)  # honeypot


class EarlyAccessResponse(BaseModel):
    status: str = "ok"


class LeadResponse(BaseModel):
    id: str
    email: str
    company: str | None
    use_case: str | None
    created_at: datetime


class WatchRequest(BaseModel):
    coordinates: Coordinates
    contact: str = Field(min_length=5, max_length=254)  # email or phone — routed by '@'
    website: str | None = Field(default=None, max_length=200)  # honeypot


class WatchResponse(BaseModel):
    # resolved = a code already exists; watching = we'll notify when assigned
    status: Literal["resolved", "watching"]
    watch_id: str | None = None
    postcode: str | None = None
    postcode_display: str | None = None
    message: str


class CleanseCreateRequest(BaseModel):
    addresses: list[str] = Field(min_length=1, max_length=500)


class CleanseJobResponse(BaseModel):
    job_id: str
    status: str
    total: int
    done: int


class CleanseResultRow(BaseModel):
    input: str
    status: str
    postcode: str | None = None
    postcode_display: str | None = None
    claimed_zip: str | None = None
    legacy_postcode: str | None = None
    zip_mismatch: bool | None = None
    confidence: float | None = None
    lat: float | None = None
    lng: float | None = None
    message: str | None = None


class LegacyZipResponse(BaseModel):
    code: str
    locality: str
    lga: str
    state: str
    facility: str
    towns: int = 1
    areas: list[str] = []
    coordinates: Coordinates | None = None
    message: str | None = None


class CleanseJobDetail(CleanseJobResponse):
    results: list[CleanseResultRow] | None = None


# Every event name the API can emit (services/events.py, workers/jobs.py).
WEBHOOK_EVENTS = frozenset(
    {"resolution.completed", "pending.resolved", "geofence.enter", "geofence.exit"}
)


class WebhookCreateRequest(BaseModel):
    url: str = Field(max_length=500)
    events: list[str] = Field(default_factory=lambda: ["resolution.completed", "pending.resolved"])

    @field_validator("events")
    @classmethod
    def _known_events(cls, v: list[str]) -> list[str]:
        unknown = sorted(set(v) - WEBHOOK_EVENTS)
        if unknown:
            raise ValueError(
                f"unknown webhook event(s): {', '.join(unknown)}; "
                f"known: {', '.join(sorted(WEBHOOK_EVENTS))}"
            )
        if not v:
            raise ValueError("subscribe to at least one event")
        return v

    @field_validator("url")
    @classmethod
    def _https_or_http(cls, v: str) -> str:
        if not v.startswith(("https://", "http://")):
            raise ValueError("webhook url must start with http(s)://")
        return v


class WebhookResponse(BaseModel):
    id: str
    url: str
    events: list[str]
    # Signing secret — returned once, from POST. List responses carry null.
    secret: str | None = None
    active: bool


class HealthResponse(BaseModel):
    status: str = "ok"
    nipost: str


class VaultLookupResponse(BaseModel):
    found: bool
    postcode: str | None = None
    coordinates: Coordinates | None = None
    handle: str
    confirmed_at: str | None = None
    source: str | None = None
