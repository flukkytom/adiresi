"""Persist the public lookup surface — suggest text, geo explorer points,
legacy-zip codes — as our own demand corpus. Fire-and-forget: a logging
failure must never break a user-facing endpoint."""

import logging

from app.db import SessionLocal
from app.models import QueryEvent

log = logging.getLogger(__name__)


async def log_lookup(
    kind: str, query: str, org_id: str | None = None, result: str | None = None
) -> None:
    try:
        async with SessionLocal() as db:
            db.add(QueryEvent(kind=kind, org_id=org_id, query=query, result=result))
            await db.commit()
    except Exception:  # noqa: BLE001 — corpus logging is best-effort
        log.warning("query log failed for %s", kind)
