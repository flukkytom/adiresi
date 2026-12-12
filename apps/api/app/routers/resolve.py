from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db import get_db
from app.deps import require_org
from app.integrations import get_nipost
from app.models import Org
from app.schemas import ResolveRequest, ResolveResponse
from app.services import resolver

router = APIRouter(prefix="/v1", tags=["resolve"])


@router.post("/resolve", response_model=ResolveResponse)
async def resolve_address(
    req: ResolveRequest,
    org: Org = Depends(require_org),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ResolveResponse:
    nipost = get_nipost(settings)
    try:
        return await resolver.resolve(req, org.id, db, settings, nipost)
    finally:
        await nipost.close()
