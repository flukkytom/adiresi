"""arq worker jobs. Run: `uv run arq app.workers.jobs.WorkerSettings`"""

import hashlib
import hmac
import json
import logging
from datetime import UTC, datetime, timedelta
from typing import ClassVar

import httpx
from arq.connections import RedisSettings
from arq.cron import cron
from arq.worker import Retry
from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.integrations import email as email_integration
from app.integrations import get_nipost, legacy_zip
from app.integrations import sms as sms_integration
from app.integrations.email import get_mailer
from app.models import (
    AddressWatch,
    CaptureSession,
    CleanseJob,
    PendingCode,
    Resolution,
    WebhookDelivery,
    WebhookEndpoint,
)
from app.schemas import ResolveRequest
from app.services import events, resolver, vault

log = logging.getLogger(__name__)
settings = get_settings()


def _sign(secret: str, body: bytes) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


async def _notify_contact(
    contact: str, subject: str, message: str, html: str | None = None
) -> None:
    """Watch contacts may be an email or a phone — route by shape."""
    if "@" in contact:
        await get_mailer(settings).send(contact, subject, message, html)
        return
    sms = sms_integration.get_sms(settings)
    try:
        await sms.send(contact, message)
    finally:
        await sms.close()


def _code_email_html(display: str, lead: str, note: str) -> str:
    card_url = f"{settings.base_url}/v1/postcode-card.svg?code={display}&src=email"
    return email_integration.layout(
        email_integration.code_card(
            display,
            lead=lead,
            extra=f"""
    <p style="color:#b9cdc2;font-size:14px;line-height:1.6;margin:16px 0 24px">
      {note}</p>
    <p style="margin:0">
      <a href="{card_url}" style="display:inline-block;background:#00c46a;color:#082013;
        padding:12px 22px;border-radius:8px;font-weight:700;font-size:14px;
        text-decoration:none">View the postcode card</a></p>""",
        )
    )


async def deliver_webhook(ctx: dict, delivery_id: str) -> None:
    async with SessionLocal() as db:
        delivery = await db.get(WebhookDelivery, delivery_id)
        if delivery is None or delivery.status == "delivered":
            return
        endpoint = await db.get(WebhookEndpoint, delivery.endpoint_id)
        if endpoint is None or not endpoint.active:
            delivery.status = "failed"
            delivery.last_error = "endpoint inactive or deleted"
            await db.commit()
            return

        body = json.dumps({"event": delivery.event, "data": delivery.payload}).encode()
        delivery.attempts += 1
        try:
            async with httpx.AsyncClient(timeout=settings.webhook_timeout_s) as http:
                resp = await http.post(
                    endpoint.url,
                    content=body,
                    headers={
                        "Content-Type": "application/json",
                        "X-Adiresi-Event": delivery.event,
                        "X-Adiresi-Signature": f"sha256={_sign(endpoint.secret, body)}",
                    },
                )
            ok = resp.is_success
            delivery.last_error = None if ok else f"HTTP {resp.status_code}"
        except Exception as exc:  # noqa: BLE001 — any delivery error is retried
            ok = False
            delivery.last_error = str(exc)[:500]

        delivery.status = "delivered" if ok else ("failed" if delivery.attempts >= 5 else "queued")
        await db.commit()

        if delivery.status == "queued":
            raise Retry(defer=delivery.attempts * 60)


async def poll_pending_codes(ctx: dict) -> int:
    """Re-check pending buildings — picks them up as NIPOST coverage expands.
    Gated on live access: the test account's codes are static fixtures, so
    polling it only burns gateway calls on points that can never resolve."""
    if not settings.nipost_live:
        return 0
    nipost = get_nipost(settings)
    resolved = 0
    try:
        async with SessionLocal() as db:
            due = (
                (
                    await db.execute(
                        select(PendingCode).where(
                            PendingCode.status == "pending",
                            PendingCode.next_poll_at <= datetime.now(UTC),
                        )
                    )
                )
                .scalars()
                .all()
            )
            for pending in due:
                pending.last_polled_at = datetime.now(UTC)
                pending.next_poll_at = datetime.now(UTC) + timedelta(
                    seconds=settings.pending_poll_seconds
                )
                try:
                    rev = await nipost.reverse(pending.lat, pending.lng)
                except Exception as exc:  # noqa: BLE001 — keep polling others
                    log.warning("pending %s poll failed: %s", pending.id, exc)
                    continue
                if not rev.found:
                    continue
                pending.status = "resolved"
                pending.resolved_at = datetime.now(UTC)
                resolution = await db.get(Resolution, pending.resolution_id)
                session = None
                if resolution:
                    resolution.status = "resolved"
                    resolution.postcode = rev.postcode
                    resolution.nipost_confidence = rev.confidence
                    if resolution.capture_session_id:
                        session = await db.get(
                            CaptureSession, resolution.capture_session_id
                        )
                    if session is not None:
                        # The customer's pin-confirm came back `pending`; the
                        # code has landed now — close the session and vault it
                        # so GET /v1/capture/{token} and vault lookups see it.
                        await vault.record_confirmed(
                            db, session, rev.postcode, pending.lat, pending.lng
                        )
                await events.emit(
                    db,
                    settings,
                    pending.org_id,
                    "pending.resolved",
                    {
                        "resolution_id": pending.resolution_id,
                        "postcode": rev.postcode,
                        "coordinates": {"lat": pending.lat, "lng": pending.lng},
                        "capture_token": session.token if session else None,
                        "customer_ref": session.customer_ref if session else None,
                    },
                )
                # Direct-to-user delivery: captures carry the customer's contact
                if session and session.contact:
                    try:
                        await _notify_contact(
                            session.contact,
                            "Your building postcode — Adiresi",
                            f"Your building postcode is {rev.display or rev.postcode} — Adiresi",
                            html=_code_email_html(
                                rev.display or rev.postcode,
                                lead="Your building postcode",
                                note=(
                                    "The address you confirmed now has an official NIPOST postcode."
                                ),
                            ),
                        )
                    except Exception as exc:  # noqa: BLE001 — notification is best-effort
                        log.warning("pending %s notify failed: %s", pending.id, exc)
                resolved += 1
            await db.commit()

            due_watches = (
                (
                    await db.execute(
                        select(AddressWatch).where(
                            AddressWatch.status == "watching",
                            AddressWatch.next_poll_at <= datetime.now(UTC),
                        )
                    )
                )
                .scalars()
                .all()
            )
            for watch in due_watches:
                watch.next_poll_at = datetime.now(UTC) + timedelta(
                    seconds=settings.pending_poll_seconds
                )
                try:
                    rev = await nipost.reverse(watch.lat, watch.lng)
                except Exception as exc:  # noqa: BLE001 — keep polling others
                    log.warning("watch %s poll failed: %s", watch.id, exc)
                    continue
                if not rev.found:
                    continue
                watch.status = "resolved"
                watch.postcode = rev.postcode
                watch.resolved_at = datetime.now(UTC)
                try:
                    await _notify_contact(
                        watch.contact,
                        "Your watched building has a postcode — Adiresi",
                        f"Your watched building now has postcode "
                        f"{rev.display or rev.postcode} — Adiresi",
                        html=_code_email_html(
                            rev.display or rev.postcode,
                            lead="Your watched building has a code",
                            note="You asked us to watch this building — a NIPOST "
                            "postcode has now been assigned to it.",
                        ),
                    )
                except Exception as exc:  # noqa: BLE001 — notification is best-effort
                    log.warning("watch %s notify failed: %s", watch.id, exc)
            await db.commit()
    finally:
        await nipost.close()
    return resolved


async def process_cleanse(ctx: dict, job_id: str) -> None:
    """Resolve every row of a cleanse job; results land as JSONB for JSON/CSV."""
    settings = get_settings()
    nipost = get_nipost(settings)
    try:
        async with SessionLocal() as db:
            job = await db.get(CleanseJob, job_id)
            if job is None or job.status == "done":
                return
            job.status = "running"
            await db.commit()

            results = []
            for addr in job.addresses:
                claimed = legacy_zip.extract_claimed_zip(addr)
                try:
                    r = await resolver.resolve(
                        ResolveRequest(text=addr), job.org_id, db, settings, nipost
                    )
                    claimed_entry = legacy_zip.lookup_by_zip(claimed) if claimed else None
                    resolved_entry = (
                        legacy_zip.lookup_by_zip(r.legacy_postcode)
                        if r.legacy_postcode
                        else None
                    )
                    # zip_mismatch: the typed zip belongs to a different state than
                    # the geocoded address — a classic bad-row signal. null = unknown.
                    mismatch = (
                        (claimed_entry.state != resolved_entry.state)
                        if claimed_entry and resolved_entry
                        else None
                    )
                    results.append(
                        {
                            "input": addr,
                            "status": r.status,
                            "postcode": r.postcode,
                            "postcode_display": r.postcode_display,
                            "claimed_zip": claimed,
                            "legacy_postcode": r.legacy_postcode,
                            "zip_mismatch": mismatch,
                            "confidence": r.confidence,
                            "lat": r.coordinates.lat if r.coordinates else None,
                            "lng": r.coordinates.lng if r.coordinates else None,
                            "message": r.message,
                        }
                    )
                except Exception as exc:  # noqa: BLE001 — row failure must not kill the job
                    log.warning("cleanse row failed: %s", exc)
                    results.append({"input": addr, "status": "failed", "message": str(exc)[:200]})
                job.done_count += 1
                if job.done_count % 10 == 0:
                    job.results = results
                    await db.commit()

            job.results = results
            job.status = "done"
            job.finished_at = datetime.now(UTC)
            await db.commit()
    except Exception:
        log.exception("cleanse job %s crashed", job_id)
        async with SessionLocal() as db:
            job = await db.get(CleanseJob, job_id)
            if job:
                job.status = "failed"
                await db.commit()
        raise
    finally:
        await nipost.close()


class WorkerSettings:
    functions: ClassVar = [deliver_webhook, process_cleanse]
    cron_jobs: ClassVar = [
        cron(poll_pending_codes, minute=set(range(0, 60, 15)), run_at_startup=False)
    ]
    redis_settings: ClassVar = RedisSettings.from_dsn(settings.redis_url)
