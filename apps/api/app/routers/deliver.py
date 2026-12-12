"""Consumer delivery — 'email me my code' and the downloadable address card."""

# ruff: noqa: E501 — SVG template lines are long by nature

import base64
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape

import segno
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db import get_db
from app.integrations import email as email_integration
from app.integrations import get_nipost
from app.integrations.nipost import NipostError
from app.services.queries import log_lookup

router = APIRouter(prefix="/v1", tags=["deliver"])


class SendRequest(BaseModel):
    email: EmailStr
    postcode: str = Field(min_length=4, max_length=20)
    locality: str | None = Field(default=None, max_length=200)
    address: str | None = Field(default=None, max_length=200)
    website: str | None = Field(default=None, max_length=200)  # honeypot


class SendResponse(BaseModel):
    status: str = "sent"
    message: str


def _font_dir() -> Path:
    local = Path(__file__).resolve().parent.parent.parent / "assets" / "fonts"
    # In the image the fonts install system-wide for fontconfig/cairosvg.
    return local if local.exists() else Path("/usr/share/fonts/truetype/adiresi")


@lru_cache
def _font_css() -> str:
    """Embed Sora inside the SVG — an <img>-loaded card can't borrow the
    page's webfonts, so without this the code width is whatever the
    viewer's fallback sans happens to be (and can overrun the QR)."""
    faces = []
    for name, weight in (
        ("Sora-Regular", 400),
        ("Sora-Bold", 700),
        ("Sora-ExtraBold", 800),
    ):
        data = base64.b64encode((_font_dir() / f"{name}.ttf").read_bytes()).decode()
        faces.append(
            f"@font-face{{font-family:'Sora';font-weight:{weight};"
            f"src:url(data:font/ttf;base64,{data}) format('truetype');}}"
        )
    return "".join(faces)


def _qr_modules(url: str) -> tuple[int, list[tuple[int, int]]]:
    matrix = list(segno.make(url, error="m").matrix)
    cells = [
        (x, y)
        for y, row in enumerate(matrix)
        for x, on in enumerate(row)
        if on
    ]
    return len(matrix), cells


def _card_svg(
    code: str, locality: str | None, card_url: str, address: str | None = None
) -> str:
    size, cells = _qr_modules(card_url)
    qr_side = 168
    cell = qr_side / size
    rects = "".join(
        f'<rect x="{x * cell:.2f}" y="{y * cell:.2f}" width="{cell:.2f}" height="{cell:.2f}"/>'
        for x, y in cells
    )
    spaced = escape(code.replace("-", " ") if "-" in code else code)
    loc = escape((locality or "Nigeria").upper())
    # Code must stay clear of the QR zone (x≈880): ExtraBold advance ≈0.65em.
    code_size = min(78, int(780 / (len(spaced) * 0.65)))
    addr_block = ""
    if address:
        addr = address.strip()
        if len(addr) > 72:
            addr = addr[:71] + "…"
        addr_block = (
            f'<text x="96" y="470" font-family="Sora, sans-serif" font-size="28" '
            f'fill="#b9cdc2">{escape(addr)}</text>'
            f'<text x="96" y="518" font-family="Sora, sans-serif" font-size="22" '
            f'letter-spacing="3" fill="#7a8a80">{loc}</text>'
        )
    else:
        addr_block = (
            f'<text x="96" y="470" font-family="Sora, sans-serif" font-size="30" '
            f'fill="#9ab5a4">{loc}</text>'
        )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="675" viewBox="0 0 1200 675">
  <defs><style>{_font_css()}</style></defs>
  <rect width="1200" height="675" rx="32" fill="#0f1a13"/>
  <rect x="48" y="48" width="1104" height="579" rx="24" fill="none" stroke="#1e2f24" stroke-width="2"/>
  <circle cx="120" cy="118" r="26" fill="#00c46a"/>
  <path d="M120 100.5 105.5 135.5 M120 100.5l14.5 35 M111.5 123.5h17" stroke="#04110a" stroke-width="5" stroke-linecap="round" fill="none"/>
  <text x="162" y="128" font-family="Sora, sans-serif" font-size="34" font-weight="800" fill="#e8f0ea">Àdír<tspan font-family="'DejaVu Sans', sans-serif">ẹ́</tspan>sì<tspan fill="#00c46a">.</tspan></text>
  <text x="96" y="240" font-family="Sora, sans-serif" font-size="24" font-weight="600" letter-spacing="4" fill="#7a8a80">OFFICIAL BUILDING POSTCODE</text>
  <text x="96" y="390" font-family="Sora, sans-serif" font-size="{code_size}" font-weight="800" letter-spacing="4" fill="#00c46a">{spaced}</text>
  {addr_block}
  <g transform="translate(902,236)">
    <rect x="-20" y="-20" width="{qr_side + 40}" height="{qr_side + 40}" rx="12" fill="#e8f0ea"/>
    <g fill="#0f1a13">{rects}</g>
  </g>
  <text x="96" y="578" font-family="Sora, sans-serif" font-size="20" fill="#46584e">NIPOST digital postcode · keep this. Share it with anyone who needs to find you</text>
  <text x="1104" y="578" text-anchor="end" font-family="Sora, sans-serif" font-size="20" fill="#46584e">adiresi.com.ng</text>
</svg>"""


@router.get("/postcode-card.svg")
async def postcode_card(
    code: str,
    locality: str | None = None,
    address: str | None = None,
    src: str | None = None,
    settings: Settings = Depends(get_settings),
) -> Response:
    """Branded address card as vector SVG — logo, code, QR back to this card."""
    if len(code) > 20 or (locality and len(locality) > 200) or (address and len(address) > 200):
        raise HTTPException(422, "code/locality/address too long")
    await log_lookup("card_view", f"{code}|{address or ''}|{locality or ''}", result=src or "direct")
    card_url = (
        f"{settings.base_url}/v1/postcode-card.svg?code={quote(code)}"
        + (f"&locality={quote(locality)}" if locality else "")
    )
    return Response(
        content=_card_svg(code, locality, card_url, address), media_type="image/svg+xml"
    )


@router.get("/postcode-card.pdf")
async def postcode_card_pdf(
    code: str,
    locality: str | None = None,
    address: str | None = None,
    src: str | None = None,
    settings: Settings = Depends(get_settings),
) -> Response:
    """Same card as a printable PDF — Sora is installed in the image so the
    brand type survives the SVG→PDF conversion (ẹ falls back per glyph)."""
    import cairosvg

    if len(code) > 20 or (locality and len(locality) > 200) or (address and len(address) > 200):
        raise HTTPException(422, "code/locality/address too long")
    await log_lookup("card_download", f"{code}|{address or ''}|{locality or ''}", result=src or "direct")
    card_url = (
        f"{settings.base_url}/v1/postcode-card.svg?code={quote(code)}"
        + (f"&locality={quote(locality)}" if locality else "")
    )
    pdf = cairosvg.svg2pdf(
        bytestring=_card_svg(code, locality, card_url, address).encode()
    )
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="adiresi-{code}.pdf"'},
    )


def _send_email_html(code: str, locality: str | None, card_url: str, pdf_url: str) -> str:
    loc = (
        f'<p style="margin:0 0 4px;color:#8a9a90;font-size:14px">{escape(locality)}</p>'
        if locality
        else ""
    )
    body = f"""
    {email_integration.code_card(escape(code), lead="Your building's official postcode")}
    {loc}
    <p style="color:#b9cdc2;font-size:14px;line-height:1.6;margin:16px 0 24px">
      This is the building's NIPOST digital postcode. Share it with anyone
      who needs to find you and they'll land at the door, not the area.</p>
    <p style="margin:0 0 8px">
      <a href="{card_url}" style="display:inline-block;background:#00c46a;color:#082013;
        padding:12px 22px;border-radius:8px;font-weight:700;font-size:14px;
        text-decoration:none">View my postcode card</a></p>
    <p style="margin:0">
      <a href="{pdf_url}" style="color:#8a9a90;font-size:13px">Download as PDF</a></p>"""
    return email_integration.layout(body)


@router.post("/send", response_model=SendResponse, status_code=202)
async def send_code(
    req: SendRequest,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SendResponse:
    """Public: email the postcode + a link to its card. Honeypot + rate-limited."""
    if req.website:
        return SendResponse(message="On its way.")

    # Public endpoint sending branded "your official postcode" mail: only ever
    # send codes NIPOST recognises, or anyone can mail any string to anyone
    # under our name.
    code = req.postcode.strip().replace(" ", "-").upper()
    nipost = get_nipost(settings)
    try:
        check = await nipost.lookup(code)
    except NipostError as exc:
        raise HTTPException(503, f"Postcode check unavailable: {exc}") from exc
    finally:
        await nipost.close()
    if not check.valid:
        raise HTTPException(422, f"{code} is not a known NIPOST postcode.")
    req.postcode = check.postcode or code

    await log_lookup("send", f"{req.postcode}|{req.address or ''}|{req.locality or ''}", result="email")
    loc = f" ({req.locality})" if req.locality else ""
    addr_q = f"&address={quote(req.address)}" if req.address else ""
    card_url = f"{settings.base_url}/v1/postcode-card.svg?code={quote(req.postcode)}{addr_q}&src=email"
    pdf_url = f"{settings.base_url}/v1/postcode-card.pdf?code={quote(req.postcode)}{addr_q}&src=email"
    if req.locality:
        loc_q = f"&locality={quote(req.locality)}"
        card_url += loc_q
        pdf_url += loc_q
    mailer = email_integration.get_mailer(settings)
    try:
        await mailer.send(
            req.email,
            f"Your building postcode: {req.postcode}",
            (
                f"Your building's official NIPOST digital postcode is {req.postcode}{loc}.\n\n"
                f"Postcode card: {card_url}\nPDF: {pdf_url}\n\n"
                "Share it with anyone who needs to find you.\n\nAdiresi — every Nigerian "
                "address, one postcode away. adiresi.com.ng"
            ),
            _send_email_html(req.postcode, req.locality, card_url, pdf_url),
        )
    except email_integration.EmailError as exc:
        raise HTTPException(502, f"Email delivery failed: {exc}") from exc
    return SendResponse(message="On its way — check your inbox.")
