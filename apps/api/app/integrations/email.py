"""Email delivery via AWS SES (af-south-1). boto3 is synchronous, so the send
is pushed to a thread; the mock keeps local dev and tests offline."""

import asyncio
import logging
from typing import Protocol

from app.config import Settings, get_settings

log = logging.getLogger(__name__)


class EmailError(Exception):
    pass


class MailerProtocol(Protocol):
    async def send(self, to: str, subject: str, text: str, html: str | None = None) -> None: ...


class SesMailer:
    def __init__(self, region: str, from_address: str):
        import boto3

        self._client = boto3.client("sesv2", region_name=region)
        self._from = from_address

    async def send(self, to: str, subject: str, text: str, html: str | None = None) -> None:
        body: dict = {"Text": {"Data": text, "Charset": "UTF-8"}}
        if html:
            body["Html"] = {"Data": html, "Charset": "UTF-8"}
        try:
            await asyncio.to_thread(
                self._client.send_email,
                FromEmailAddress=self._from,
                Destination={"ToAddresses": [to]},
                Content={
                    "Simple": {
                        "Subject": {"Data": subject, "Charset": "UTF-8"},
                        "Body": body,
                    }
                },
            )
        except Exception as exc:
            raise EmailError(str(exc)) from exc


class MockMailer:
    def __init__(self):
        self.sent: list[tuple[str, str, str, str | None]] = []

    async def send(self, to: str, subject: str, text: str, html: str | None = None) -> None:
        self.sent.append((to, subject, text, html))
        log.info("MOCK EMAIL to %s: %s", to, subject)


def get_mailer(settings: Settings | None = None) -> MailerProtocol:
    settings = settings or get_settings()
    if settings.email_provider == "ses":
        return SesMailer(settings.ses_region, settings.ses_from)
    return MockMailer()


_BRAND_BG = "#0f2118"
_BRAND_GREEN = "#00c46a"
_LOGO_URL = "https://adiresi.com.ng/adiresi-lockup-light.png"


def layout(body: str, *, footer: str = "") -> str:
    """Shared branded wrapper — every customer email goes through this."""
    footer_html = footer or (
        "You're getting this because you asked Adiresi to watch an address. "
        "Find any Nigerian building's postcode at "
        '<a href="https://adiresi.com.ng" style="color:#8a9a90">adiresi.com.ng</a>'
    )
    return f"""<!doctype html>
<html><head>
<link href="https://fonts.googleapis.com/css2?family=Sora:wght@400;600;700&display=swap"
  rel="stylesheet">
</head>
<body style="margin:0;padding:24px 12px;background:{_BRAND_BG};
  font-family:'Sora',Arial,Helvetica,sans-serif">
  <div style="max-width:480px;margin:0 auto">
    <img src="{_LOGO_URL}" alt="Adiresi" width="132"
      style="display:block;margin:0 0 28px" />
    {body}
    <p style="color:#5a6a60;font-size:12px;line-height:1.6;
      border-top:1px solid #1e3a2a;padding-top:16px;margin:28px 0 0">
      {footer_html}</p>
  </div>
</body></html>"""


def code_card(code: str, *, lead: str, extra: str = "") -> str:
    """The shared 'here is a postcode' block used by watch/assigned emails."""
    return f"""
    <p style="color:#8a9a90;font-size:13px;letter-spacing:.08em;
      text-transform:uppercase;margin:0 0 8px">{lead}</p>
    <p style="color:#e8f4ec;font-size:34px;font-weight:700;letter-spacing:.06em;
      font-family:'Courier New',monospace;margin:0 0 8px">{code}</p>
    {extra}"""
