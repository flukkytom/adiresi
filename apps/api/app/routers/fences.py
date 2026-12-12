"""Geofencing — org-scoped circular fences plus location pings.

Register a fence (a customer's confirmed pin, a depot, a market), then ping
asset positions. Edge transitions fire geofence.enter / geofence.exit
webhooks — proof-of-delivery is "the rider's device crossed the confirmed
radius".
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db import get_db
from app.deps import require_org
from app.models import Geofence, GeofenceState, Org
from app.services import events
from app.utils import haversine_m

router = APIRouter(prefix="/v1/geofences", tags=["geofences"])


class FenceIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    radius_m: int = Field(ge=10, le=50_000)


class FencePatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    radius_m: int | None = Field(default=None, ge=10, le=50_000)


class FenceOut(BaseModel):
    id: str
    name: str
    lat: float
    lng: float
    radius_m: int
    created_at: str | None = None


def _out(f: Geofence) -> FenceOut:
    return FenceOut(
        id=f.id,
        name=f.name,
        lat=f.lat,
        lng=f.lng,
        radius_m=f.radius_m,
        created_at=f.created_at.isoformat() if f.created_at else None,
    )


async def _fence(fence_id: str, org_id: str, db: AsyncSession) -> Geofence:
    f = (
        await db.execute(select(Geofence).where(Geofence.id == fence_id, Geofence.org_id == org_id))
    ).scalar_one_or_none()
    if f is None:
        raise HTTPException(404, "Fence not found")
    return f


@router.post("", response_model=FenceOut, status_code=201)
async def create_fence(
    body: FenceIn,
    org: Org = Depends(require_org),
    db: AsyncSession = Depends(get_db),
) -> FenceOut:
    f = Geofence(org_id=org.id, **body.model_dump())
    db.add(f)
    await db.commit()
    await db.refresh(f)
    return _out(f)


@router.get("", response_model=list[FenceOut])
async def list_fences(
    org: Org = Depends(require_org),
    db: AsyncSession = Depends(get_db),
) -> list[FenceOut]:
    rows = (
        (
            await db.execute(
                select(Geofence)
                .where(Geofence.org_id == org.id)
                .order_by(Geofence.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return [_out(f) for f in rows]


@router.get("/{fence_id}", response_model=FenceOut)
async def get_fence(
    fence_id: str,
    org: Org = Depends(require_org),
    db: AsyncSession = Depends(get_db),
) -> FenceOut:
    return _out(await _fence(fence_id, org.id, db))


@router.patch("/{fence_id}", response_model=FenceOut)
async def update_fence(
    fence_id: str,
    body: FencePatch,
    org: Org = Depends(require_org),
    db: AsyncSession = Depends(get_db),
) -> FenceOut:
    f = await _fence(fence_id, org.id, db)
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(f, k, v)
    await db.commit()
    await db.refresh(f)
    return _out(f)


@router.delete("/{fence_id}", status_code=204)
async def delete_fence(
    fence_id: str,
    org: Org = Depends(require_org),
    db: AsyncSession = Depends(get_db),
) -> None:
    f = await _fence(fence_id, org.id, db)
    await db.execute(delete(GeofenceState).where(GeofenceState.fence_id == f.id))
    await db.delete(f)
    await db.commit()


class PingIn(BaseModel):
    asset_id: str = Field(min_length=1, max_length=120)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


class PingFenceResult(BaseModel):
    fence_id: str
    name: str
    inside: bool
    distance_m: int
    transition: str | None = None  # "enter" | "exit" | None


class PingOut(BaseModel):
    asset_id: str
    fences: list[PingFenceResult]


@router.post("/ping", response_model=PingOut)
async def ping(
    body: PingIn,
    org: Org = Depends(require_org),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PingOut:
    """Evaluate one position against every fence the org owns. Enter/exit
    transitions emit webhooks; steady state is silent."""
    fences = (await db.execute(select(Geofence).where(Geofence.org_id == org.id))).scalars().all()
    results: list[PingFenceResult] = []
    for f in fences:
        dist = haversine_m(body.lat, body.lng, f.lat, f.lng)
        inside = dist <= f.radius_m
        state = (
            await db.execute(
                select(GeofenceState).where(
                    GeofenceState.fence_id == f.id,
                    GeofenceState.asset_id == body.asset_id,
                )
            )
        ).scalar_one_or_none()
        transition = None
        if state is None:
            state = GeofenceState(
                fence_id=f.id,
                asset_id=body.asset_id,
                inside=inside,
                lat=body.lat,
                lng=body.lng,
            )
            db.add(state)
            if inside:
                transition = "enter"  # first sighting inside counts as arrival
        else:
            state.lat = body.lat
            state.lng = body.lng
            if state.inside != inside:
                transition = "enter" if inside else "exit"
                state.inside = inside
        results.append(
            PingFenceResult(
                fence_id=f.id,
                name=f.name,
                inside=inside,
                distance_m=int(dist),
                transition=transition,
            )
        )
        if transition:
            await events.emit(
                db,
                settings,
                org.id,
                f"geofence.{transition}",
                {
                    "fence_id": f.id,
                    "fence_name": f.name,
                    "asset_id": body.asset_id,
                    "lat": body.lat,
                    "lng": body.lng,
                },
            )
    await db.commit()
    return PingOut(asset_id=body.asset_id, fences=results)
