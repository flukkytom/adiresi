from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql+asyncpg://adiresi:adiresi@localhost:55432/adiresi"
    redis_url: str = "redis://localhost:6379"
    base_url: str = "http://localhost:8000"
    capture_base_url: str = "http://localhost:5173"

    nipost_api_key: str | None = None
    nipost_base_url: str = "https://api.postcode.gov.ng"
    nipost_mock: bool = False
    nipost_org_id: str | None = None  # dashboard/admin reference — not sent on API calls
    # True only once NIPOST grants live access. The test account's codes are
    # static fixtures — no new code will ever "land", so the pending-code
    # poller is gated off until then.
    nipost_live: bool = False

    # Auto-accept policy: NIPOST grade must be >= this, composite >= the floor.
    auto_accept_grade: str = "medium"
    auto_accept_confidence: float = 0.35

    google_maps_api_key: str | None = None
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-haiku-4-5"

    sms_provider: str = "mock"  # "termii" when TERMII_API_KEY is set
    termii_api_key: str | None = None
    termii_sender_id: str = "Adiresi"
    # "generic" = promotional route (blocked on DND numbers, MTN night curfew);
    # "dnd" = transactional route — needs Termii activation + whitelisting
    termii_channel: str = "generic"

    email_provider: str = "mock"  # "ses" in production
    ses_region: str = "af-south-1"
    ses_from: str = "Adiresi <hello@adiresi.com.ng>"

    pending_poll_seconds: int = 3600
    webhook_timeout_s: float = 10.0

    # Google OAuth + dashboard sessions
    google_client_id: str | None = None
    google_client_secret: str | None = None
    google_oauth_redirect: str = "http://localhost:8000/v1/auth/google/callback"
    console_url: str = "http://localhost:5180"
    session_ttl_hours: int = 720  # 30 days

    # Self-serve keys
    max_keys_per_org: int = 3

    # DruxShield bot defense — scores public-endpoint requests, 403 on "block"
    drux_shield_api_key: str | None = None
    drux_domain_id: str | None = None
    drux_enforce: bool = True

    cors_origins: list[str] = ["*"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
