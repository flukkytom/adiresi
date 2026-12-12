import csv
import io

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db import get_db
from app.deps import require_org
from app.models import CleanseJob, Org
from app.schemas import (
    CleanseCreateRequest,
    CleanseJobDetail,
    CleanseJobResponse,
    CleanseResultRow,
)
from app.services import events

router = APIRouter(prefix="/v1/cleanse", tags=["cleanse"])

CSV_FIELDS = [
    "input",
    "status",
    "postcode",
    "postcode_display",
    "claimed_zip",
    "legacy_postcode",
    "zip_mismatch",
    "confidence",
    "lat",
    "lng",
    "message",
]


@router.post("", response_model=CleanseJobResponse, status_code=202)
async def create_cleanse(
    req: CleanseCreateRequest,
    org: Org = Depends(require_org),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CleanseJobResponse:
    """Bulk resolve a list of free-form addresses — results as JSON or CSV."""
    job = CleanseJob(org_id=org.id, total=len(req.addresses), addresses=req.addresses)
    db.add(job)
    await db.commit()

    pool = await events.get_pool(settings)
    if pool is None:
        job.status = "failed"
        await db.commit()
        raise HTTPException(503, "Job queue unavailable — try again shortly")
    await pool.enqueue_job("process_cleanse", job.id)

    return CleanseJobResponse(job_id=job.id, status=job.status, total=job.total, done=0)


async def _load_job(job_id: str, org: Org, db: AsyncSession) -> CleanseJob:
    job = await db.get(CleanseJob, job_id)
    if job is None or job.org_id != org.id:
        raise HTTPException(404, "Unknown cleanse job")
    return job


@router.get("/{job_id}", response_model=CleanseJobDetail)
async def get_cleanse(
    job_id: str, org: Org = Depends(require_org), db: AsyncSession = Depends(get_db)
) -> CleanseJobDetail:
    job = await _load_job(job_id, org, db)
    return CleanseJobDetail(
        job_id=job.id,
        status=job.status,
        total=job.total,
        done=job.done_count,
        results=[CleanseResultRow(**r) for r in job.results] if job.results else None,
    )


@router.get("/{job_id}/csv")
async def cleanse_csv(
    job_id: str, org: Org = Depends(require_org), db: AsyncSession = Depends(get_db)
) -> Response:
    job = await _load_job(job_id, org, db)
    if job.status != "done" or not job.results:
        raise HTTPException(409, f"Job is {job.status} — results not ready")

    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=CSV_FIELDS)
    writer.writeheader()
    writer.writerows(job.results)
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="cleanse-{job.id}.csv"'},
    )
