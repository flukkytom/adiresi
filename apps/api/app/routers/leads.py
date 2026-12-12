from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import require_org
from app.models import Lead, Org
from app.schemas import EarlyAccessRequest, EarlyAccessResponse, LeadResponse

router = APIRouter(prefix="/v1", tags=["early-access"])


@router.post("/early-access", response_model=EarlyAccessResponse, status_code=201)
async def early_access(
    req: EarlyAccessRequest, db: AsyncSession = Depends(get_db)
) -> EarlyAccessResponse:
    # Honeypot: bots fill the hidden "website" field — accept silently, store nothing.
    if req.website:
        return EarlyAccessResponse()
    db.add(
        Lead(
            email=req.email.strip().lower(),
            company=req.company,
            use_case=req.use_case,
        )
    )
    await db.commit()
    return EarlyAccessResponse()


@router.get("/leads", response_model=list[LeadResponse])
async def list_leads(
    org: Org = Depends(require_org), db: AsyncSession = Depends(get_db)
) -> list[LeadResponse]:
    """Platform-wide early-access signups — admin orgs only."""
    if not org.is_admin:
        raise HTTPException(403, "Leads are a platform-admin surface")
    leads = (
        (await db.execute(select(Lead).order_by(Lead.created_at.desc()).limit(500)))
        .scalars()
        .all()
    )
    return [
        LeadResponse(
            id=lead.id,
            email=lead.email,
            company=lead.company,
            use_case=lead.use_case,
            created_at=lead.created_at,
        )
        for lead in leads
    ]
