import secrets

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import require_org
from app.models import Org, WebhookEndpoint
from app.schemas import WebhookCreateRequest, WebhookResponse

router = APIRouter(prefix="/v1/webhooks", tags=["webhooks"])


@router.get("", response_model=list[WebhookResponse])
async def list_webhooks(
    org: Org = Depends(require_org), db: AsyncSession = Depends(get_db)
) -> list[WebhookResponse]:
    endpoints = (
        (await db.execute(select(WebhookEndpoint).where(WebhookEndpoint.org_id == org.id)))
        .scalars()
        .all()
    )
    # The signing secret is shown once, on create — never on list.
    return [_to_response(e, include_secret=False) for e in endpoints]


@router.post("", response_model=WebhookResponse, status_code=201)
async def create_webhook(
    req: WebhookCreateRequest,
    org: Org = Depends(require_org),
    db: AsyncSession = Depends(get_db),
) -> WebhookResponse:
    ep = WebhookEndpoint(
        org_id=org.id, url=req.url, events=req.events, secret=secrets.token_hex(16)
    )
    db.add(ep)
    await db.commit()
    return _to_response(ep)


@router.delete("/{endpoint_id}", status_code=204)
async def delete_webhook(
    endpoint_id: str,
    org: Org = Depends(require_org),
    db: AsyncSession = Depends(get_db),
) -> None:
    ep = await db.get(WebhookEndpoint, endpoint_id)
    if ep is None or ep.org_id != org.id:
        raise HTTPException(404, "Unknown webhook endpoint")
    await db.delete(ep)
    await db.commit()


def _to_response(ep: WebhookEndpoint, *, include_secret: bool = True) -> WebhookResponse:
    return WebhookResponse(
        id=ep.id,
        url=ep.url,
        events=ep.events,
        secret=ep.secret if include_secret else None,
        active=ep.active,
    )
