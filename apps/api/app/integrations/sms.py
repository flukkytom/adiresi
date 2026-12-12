"""SMS delivery for capture links. Termii is the default Nigerian provider;
Africa's Talking can slot in behind the same protocol later."""

import logging
from typing import Protocol

import httpx

from app.config import Settings, get_settings

log = logging.getLogger(__name__)

TERMII_SEND_URL = "https://api.ng.termii.com/api/sms/send"


class SmsError(Exception):
    pass


class SmsProtocol(Protocol):
    async def send(self, to: str, message: str) -> None: ...
    async def close(self) -> None: ...


class TermiiClient:
    def __init__(self, api_key: str, sender_id: str = "Adiresi", channel: str = "generic"):
        self._http = httpx.AsyncClient(timeout=15)
        self._api_key = api_key
        self._sender_id = sender_id
        self._channel = channel

    async def send(self, to: str, message: str) -> None:
        # Termii wants international format without "+"
        to = to.lstrip("+")
        resp = await self._http.post(
            TERMII_SEND_URL,
            json={
                "api_key": self._api_key,
                "to": to,
                "from": self._sender_id,
                "sms": message,
                "type": "plain",
                "channel": self._channel,
            },
        )
        if resp.status_code != 200:
            raise SmsError(f"Termii HTTP {resp.status_code}: {resp.text[:200]}")
        body = resp.json()
        if body.get("code") not in (None, "ok"):
            raise SmsError(f"Termii error: {body}")

    async def close(self) -> None:
        await self._http.aclose()


class MockSmsClient:
    def __init__(self):
        self.sent: list[tuple[str, str]] = []

    async def send(self, to: str, message: str) -> None:
        self.sent.append((to, message))
        log.info("MOCK SMS to %s: %s", to, message)

    async def close(self) -> None:
        return None


def get_sms(settings: Settings | None = None) -> SmsProtocol:
    settings = settings or get_settings()
    if settings.sms_provider == "termii" and settings.termii_api_key:
        return TermiiClient(
            settings.termii_api_key, settings.termii_sender_id, settings.termii_channel
        )
    return MockSmsClient()


def capture_message(url: str, business_name: str | None = None) -> str:
    prefix = f"{business_name}: " if business_name else ""
    return f"{prefix}Confirm your delivery address here: {url} — Adiresi"
