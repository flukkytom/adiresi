"""Contact-data validation — Nigerian phone normalisation + carrier detection,
email syntax + MX check. Loqate-parity endpoints; every call is logged for
the demand corpus."""

import asyncio
import re

import dns.exception
import dns.resolver
from email_validator import EmailNotValidError, validate_email
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import require_org
from app.models import Org
from app.services.queries import log_lookup

router = APIRouter(prefix="/v1/validate", tags=["validate"])

# NG mobile prefixes → carrier. First three digits of the national number
# (i.e. 0803… local = "803" here).
_CARRIERS = {
    "mtn": {
        "703",
        "704",
        "706",
        "803",
        "806",
        "810",
        "813",
        "814",
        "816",
        "903",
        "906",
        "913",
        "916",
    },
    "airtel": {"701", "708", "802", "808", "812", "901", "902", "904", "907", "912"},
    "glo": {"705", "805", "807", "811", "815", "905", "915"},
    "9mobile": {"809", "817", "818", "908", "909"},
    "ntel": {"804"},
}
_PREFIX_TO_CARRIER = {p: c for c, prefixes in _CARRIERS.items() for p in prefixes}


class PhoneResponse(BaseModel):
    valid: bool
    normalized: str | None = None  # +234…
    carrier: str | None = None
    line_type: str | None = None


@router.get("/phone", response_model=PhoneResponse)
async def validate_phone(
    number: str = Query(min_length=7, max_length=20),
    org: Org = Depends(require_org),
    db: AsyncSession = Depends(get_db),
) -> PhoneResponse:
    """Normalise to +234 E.164 and detect the Nigerian carrier. Accepts
    0803…, +234803… and 234803… formats."""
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
    carrier = _PREFIX_TO_CARRIER.get(national[:3]) if valid else None
    await log_lookup(
        "validate_phone",
        number,
        org_id=org.id,
        result=carrier or ("valid" if valid else "invalid"),
    )
    return PhoneResponse(
        valid=valid,
        normalized=f"+234{national}" if valid else None,
        carrier=carrier,
        line_type="mobile" if valid else None,
    )


class EmailResponse(BaseModel):
    valid: bool
    normalized: str | None = None
    domain: str | None = None
    mx: bool | None = None


def _check_email(raw: str) -> EmailResponse:
    try:
        info = validate_email(raw, check_deliverability=False)
    except EmailNotValidError:
        return EmailResponse(valid=False)
    domain = info.normalized.split("@")[1]
    try:
        mx = bool(dns.resolver.resolve(domain, "MX"))
    except dns.exception.DNSException:
        mx = False
    return EmailResponse(valid=True, normalized=info.normalized, domain=domain, mx=mx)


@router.get("/email", response_model=EmailResponse)
async def validate_email_route(
    address: str = Query(min_length=3, max_length=320),
    org: Org = Depends(require_org),
    db: AsyncSession = Depends(get_db),
) -> EmailResponse:
    """Syntax + domain MX check (DNS lookup runs in a thread — it blocks)."""
    result = await asyncio.to_thread(_check_email, address)
    await log_lookup(
        "validate_email",
        address,
        org_id=org.id,
        result="valid" if result.valid else "invalid",
    )
    return result
