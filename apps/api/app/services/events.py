"""Emit org events → WebhookDelivery rows + arq enqueue for delivery."""

import logging

from arq.connections import ArqRedis, create_pool
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.models import WebhookDelivery, WebhookEndpoint

log = logging.getLogger(__name__)

_pool: ArqRedis | None = None


async def get_pool(settings: Settings) -> ArqRedis | None:
    global _pool
    if _pool is None:
        try:
            from arq.connections import RedisSettings

            _pool = await create_pool(RedisSettings.from_dsn(settings.redis_url))
        except Exception:  # noqa: BLE001 — redis is optional at this layer
            log.warning("Redis unavailable — webhook deliveries will stay queued")
    return _pool


async def emit(
    db: AsyncSession, settings: Settings, org_id: str, event: str, payload: dict
) -> None:
    endpoints = (
        (
            await db.execute(
                select(WebhookEndpoint).where(
                    WebhookEndpoint.org_id == org_id, WebhookEndpoint.active.is_(True)
                )
            )
        )
        .scalars()
        .all()
    )
    if not endpoints:
        return
    pool = await get_pool(settings)
    for ep in endpoints:
        if ep.events and event not in ep.events:
            continue
        delivery = WebhookDelivery(endpoint_id=ep.id, event=event, payload=payload)
        db.add(delivery)
        await db.flush()
        if pool is not None:
            await pool.enqueue_job("deliver_webhook", delivery.id)
