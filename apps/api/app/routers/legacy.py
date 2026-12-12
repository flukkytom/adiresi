from fastapi import APIRouter, HTTPException

from app.integrations import legacy_zip
from app.schemas import LegacyZipResponse
from app.services.queries import log_lookup

router = APIRouter(prefix="/v1", tags=["legacy-zip"])


@router.get("/legacy-zip/{code}", response_model=LegacyZipResponse)
async def get_legacy_zip(code: str) -> LegacyZipResponse:
    """What a legacy 6-digit postal code covered — a post office catchment,
    not a building. Public and rate-limited."""
    entry = legacy_zip.lookup_by_zip(code)
    await log_lookup("legacy_zip", code, result=entry.locality if entry else "miss")
    if entry is None:
        raise HTTPException(404, "That code isn't in the legacy postcode records.")
    towns_note = f" covering {entry.towns} towns and villages" if entry.towns > 1 else ""
    return LegacyZipResponse(
        code=entry.code,
        locality=entry.locality,
        lga=entry.lga,
        state=entry.state,
        facility=entry.facility,
        towns=entry.towns,
        areas=list(entry.areas),
        coordinates=(
            {"lat": entry.lat, "lng": entry.lng}
            if entry.lat is not None and entry.lng is not None
            else None
        ),
        message=(
            f"{entry.code} was the catchment code for {entry.locality}, {entry.lga} LGA"
            f"{towns_note}. Buildings inside it each carry their own "
            "11-character postcode now."
        ),
    )
