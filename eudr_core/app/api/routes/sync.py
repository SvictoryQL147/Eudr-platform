"""Sync for the offline field kit.

A field agent's phone saves farmers, farm boundaries and boundary walks
while there's no signal, each with its own client_ref (a random id made on
the phone). When the phone is back online it posts them here in the order
they were captured. Each item is saved on its own, so one bad item never
blocks the rest, and an item whose client_ref is already saved comes back
as "exists" with its id: a phone that loses signal mid-sync can simply
send everything again without creating duplicates.

Items can refer to records made on the phone in the same or an earlier
sync: a farm names its farmer by farmer_client_ref, a walk names its farm
by farm_client_ref."""
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from geoalchemy2.shape import from_shape
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.routes.farmers import _set_consent
from app.api.routes.farms import _estimate_area_hectares, _validate_ring
from app.api.routes.walks import WalkPointIn, _record
from app.auth import get_current_user, get_owned
from app.database import get_db
from app.models import core as models
from app.permissions import writes_require
from app.services.walk_tracks import MAX_POINTS
from app.services.walkproof import TrackPoint

router = APIRouter(prefix="/api/v1/sync", tags=["sync"], dependencies=[writes_require("records.write")])

REF = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


class FarmerItem(BaseModel):
    kind: Literal["farmer"]
    client_ref: str = REF
    full_name: str = Field(min_length=2, max_length=255)
    phone_number: str | None = Field(default=None, max_length=64)
    national_id_number: str | None = Field(default=None, max_length=128)
    community: str | None = Field(default=None, max_length=255)
    state: str | None = Field(default=None, max_length=128)
    consent_method: str | None = None
    consent_given_at: datetime | None = None


class FarmItem(BaseModel):
    kind: Literal["farm"]
    client_ref: str = REF
    name: str | None = Field(default=None, max_length=255)
    farmer_id: str | None = None
    farmer_client_ref: str | None = None
    polygon_ring: list[tuple[float, float]] | None = Field(default=None, max_length=5000)


class WalkItem(BaseModel):
    kind: Literal["walk"]
    client_ref: str = REF
    farm_id: str | None = None
    farm_client_ref: str | None = None
    points: list[WalkPointIn] = Field(min_length=3, max_length=MAX_POINTS)
    mock_location: bool | None = None
    step_count: int | None = Field(default=None, ge=0, le=10_000_000)


class SyncIn(BaseModel):
    items: list[FarmerItem | FarmItem | WalkItem] = Field(min_length=1, max_length=200)


class SyncResult(BaseModel):
    client_ref: str
    kind: str
    status: Literal["created", "exists", "error"]
    id: str | None = None
    detail: str | None = None


def _by_ref(db: Session, model, org: str, ref: str | None):
    if not ref:
        return None
    return db.query(model).filter(model.organization_id == org, model.client_ref == ref).first()


@router.post("", response_model=list[SyncResult])
def sync(payload: SyncIn, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    org = user.organization_id
    results: list[SyncResult] = []
    for item in payload.items:
        model = {"farmer": models.Farmer, "farm": models.Farm, "walk": models.BoundaryWalk}[item.kind]
        found = _by_ref(db, model, org, item.client_ref)
        if found is not None:
            results.append(SyncResult(client_ref=item.client_ref, kind=item.kind, status="exists", id=str(found.id)))
            continue
        try:
            if isinstance(item, FarmerItem):
                f = models.Farmer(organization_id=org, client_ref=item.client_ref, full_name=item.full_name.strip(),
                                  phone_number=item.phone_number, national_id_number=item.national_id_number,
                                  community=item.community, state=item.state)
                if item.consent_method:
                    _set_consent(f, item.consent_method, item.consent_given_at, user)
                db.add(f)
                db.commit()
                new_id = f.id
            elif isinstance(item, FarmItem):
                farmer_id = item.farmer_id
                if farmer_id:
                    get_owned(db, models.Farmer, farmer_id, user, "Farmer")
                elif item.farmer_client_ref:
                    farmer = _by_ref(db, models.Farmer, org, item.farmer_client_ref)
                    if farmer is None:
                        raise HTTPException(status_code=422, detail="Its farmer hasn't synced yet")
                    farmer_id = farmer.id
                farm = models.Farm(organization_id=org, client_ref=item.client_ref, farmer_id=farmer_id, name=item.name)
                if item.polygon_ring:
                    farm.polygon = from_shape(_validate_ring(item.polygon_ring), srid=4326)
                    farm.area_hectares = round(_estimate_area_hectares(item.polygon_ring), 4)
                db.add(farm)
                db.commit()
                new_id = farm.id
            else:
                if item.farm_id:
                    farm = get_owned(db, models.Farm, item.farm_id, user, "Farm")
                else:
                    farm = _by_ref(db, models.Farm, org, item.farm_client_ref)
                    if farm is None:
                        raise HTTPException(status_code=422, detail="Its farm hasn't synced yet")
                points = [TrackPoint(p.lat, p.lon, p.t, p.accuracy_m) for p in item.points]
                walk = _record(db, farm, user, "app", points, None, item.mock_location, item.step_count,
                               client_ref=item.client_ref)
                new_id = walk.id
            results.append(SyncResult(client_ref=item.client_ref, kind=item.kind, status="created", id=str(new_id)))
        except HTTPException as exc:
            db.rollback()
            results.append(SyncResult(client_ref=item.client_ref, kind=item.kind, status="error", detail=str(exc.detail)))
        except IntegrityError:
            # the same item arrived twice at once (two tabs, a retried request)
            db.rollback()
            found = _by_ref(db, model, org, item.client_ref)
            if found is None:
                raise
            results.append(SyncResult(client_ref=item.client_ref, kind=item.kind, status="exists", id=str(found.id)))
    return results
