"""DruxShield — bot scoring for the public API surface.

Docs: https://drux.space/shield/docs
Verdicts are cached per-IP for 5 minutes (their guidance) and the call
fails open — a Shield outage must never take our API down.
"""

import logging
import time

import httpx

from app.config import Settings

log = logging.getLogger(__name__)

SCORE_URL = "https://drux.space/api/shield/v1/score"
CACHE_TTL = 300.0  # docs: score the same IP at most once per 5 minutes

_cache: dict[str, tuple[float, dict]] = {}


async def score_request(
    ip: str, user_agent: str, url: str, method: str, settings: Settings
) -> dict | None:
    """Score one request; None = unscored (no key, error, timeout)."""
    if not settings.drux_shield_api_key:
        return None
    now = time.monotonic()
    # Keyed on ip+ua — verdicts vary by user-agent, so a scraper-UA request
    # must not poison the cache for browsers on the same IP.
    cache_key = f"{ip}|{hash(user_agent)}"
    hit = _cache.get(cache_key)
    if hit and hit[0] > now:
        return hit[1]
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            r = await client.post(
                SCORE_URL,
                headers={"x-api-key": settings.drux_shield_api_key},
                json={
                    "ip": ip,
                    "user_agent": user_agent,
                    "url": url,
                    "method": method,
                    "domain_id": settings.drux_domain_id,
                },
            )
        if r.status_code != 200:
            return None
        verdict = r.json()
    except Exception:  # noqa: BLE001 — fail open, per the docs
        return None
    if len(_cache) > 20_000:
        stale = [k for k, (exp, _) in _cache.items() if exp <= now]
        for k in stale:
            del _cache[k]
    _cache[cache_key] = (now + CACHE_TTL, verdict)
    return verdict
