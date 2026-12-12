from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import require_org
from app.models import Org, VerifiedAddress
from app.schemas import Coordinates, VaultLookupResponse
from app.utils import normalize_handle

router = APIRouter(prefix="/v1/vault", tags=["vault"])


@router.get("/lookup", response_model=VaultLookupResponse)
async def vault_lookup(
    handle: str = Query(min_length=3, max_length=200),
    org: Org = Depends(require_org),
    db: AsyncSession = Depends(get_db),
) -> VaultLookupResponse:
    """Has this customer already pin-confirmed an address? If so the merchant
    can skip the whole capture flow and reuse the verified record."""
    h = normalize_handle(handle)
    row = (
        await db.execute(
            select(VerifiedAddress).where(
                VerifiedAddress.org_id == org.id, VerifiedAddress.handle == h
            )
        )
    ).scalar_one_or_none()
    if row is None:
        return VaultLookupResponse(found=False, handle=h)
    return VaultLookupResponse(
        found=True,
        postcode=row.postcode,
        coordinates=Coordinates(lat=row.lat, lng=row.lng),
        handle=h,
        confirmed_at=row.confirmed_at.isoformat() if row.confirmed_at else None,
        source=row.source,
    )
