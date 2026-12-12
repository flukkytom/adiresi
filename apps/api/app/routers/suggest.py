from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db import get_db
from app.deps import require_org
from app.integrations import google_maps
from app.models import Org
from app.schemas import SuggestionItem, SuggestResponse
from app.services.queries import log_lookup

router = APIRouter(prefix="/v1", tags=["suggest"])


@router.get("/suggest", response_model=SuggestResponse)
async def suggest(
    q: str = Query(min_length=3, max_length=300),
    session: str | None = Query(default=None, max_length=64),
    org: Org = Depends(require_org),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SuggestResponse:
    del db
    items = await google_maps.places_autocomplete(
        q, settings.google_maps_api_key, session_token=session
    )
    await log_lookup("suggest", q, org_id=org.id, result=str(len(items)))
    return SuggestResponse(
        suggestions=[
            SuggestionItem(id=s.id, label=s.label, secondary=s.secondary, source=s.source)
            for s in items
        ]
    )
