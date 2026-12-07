from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse
from geoalchemy2.shape import to_shape
from sqlalchemy import or_
from sqlalchemy.orm import Session, selectinload

from app.permissions import require, writes_require
from app.auth import get_current_user, get_owned
from app.database import get_db
from app.models import core as models
from app.schemas.core import ConsentIn, FarmerCreate, FarmerListItem, FarmerOut, FarmerUpdate
from app.services import audit

router = APIRouter(prefix="/api/v1/farmers", tags=["farmers"], dependencies=[writes_require("records.write")])


MASK = "\u2022\u2022\u2022\u2022"


def _set_consent(farmer: models.Farmer, method: str, given_at: datetime | None, user: models.User) -> None:
    if method not in models.CONSENT_METHODS:
        raise HTTPException(status_code=422, detail=f"Consent method must be one of: {', '.join(models.CONSENT_METHODS)}")
    now = datetime.now(timezone.utc)
    if given_at and given_at.tzinfo is None:
        given_at = given_at.replace(tzinfo=timezone.utc)
    if given_at and given_at > now:
        raise HTTPException(status_code=422, detail="Consent can't be dated in the future")
    farmer.consent_method = method
    farmer.consent_given_at = given_at or now
    farmer.consent_recorded_by_name = user.name
    farmer.consent_withdrawn_at = None


def _sees_full_id(user: models.User) -> bool:
    """National ID numbers are personal data (NDPA). Field agents enter them
    but only see the last 4 digits afterwards; other roles see them in full."""
    return user.role != models.UserRole.FIELD_AGENT


def _out(f: models.Farmer, user: models.User) -> FarmerOut:
    out = FarmerOut.model_validate(f)
    if out.national_id_number and not _sees_full_id(user):
        out.national_id_number = MASK + out.national_id_number[-4:]
    return out


def _list_item(f: models.Farmer, user: models.User) -> FarmerListItem:
    farms = f.farms or []
    return FarmerListItem(
        **_out(f, user).model_dump(),
        farm_count=len(farms),
        mapped_farm_count=sum(1 for fm in farms if fm.polygon is not None),
        total_hectares=round(sum(fm.area_hectares or 0 for fm in farms), 3),
    )


@router.get("", response_model=list[FarmerListItem])
def list_farmers(
    q: str | None = Query(default=None, description="Search name, phone, community or state"),
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = (
        db.query(models.Farmer)
        .options(selectinload(models.Farmer.farms))
        .filter(models.Farmer.organization_id == user.organization_id)
    )
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(
                models.Farmer.full_name.ilike(like),
                models.Farmer.phone_number.ilike(like),
                models.Farmer.community.ilike(like),
                models.Farmer.state.ilike(like),
            )
        )
    return [_list_item(f, user) for f in query.order_by(models.Farmer.created_at.desc()).all()]


@router.post("", response_model=FarmerOut, status_code=status.HTTP_201_CREATED)
def create_farmer(
    payload: FarmerCreate,
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = payload.model_dump(exclude={"organization_id", "consent_method", "consent_given_at"})
    farmer = models.Farmer(organization_id=user.organization_id, **data)
    if payload.consent_method:
        _set_consent(farmer, payload.consent_method, payload.consent_given_at, user)
    if farmer.external_ref:
        clash = db.query(models.Farmer.id).filter(models.Farmer.organization_id == user.organization_id,
                                                  models.Farmer.external_ref == farmer.external_ref).first()
        if clash:
            raise HTTPException(status_code=409, detail=f"A farmer with code {farmer.external_ref} already exists")
    db.add(farmer)
    db.commit()
    db.refresh(farmer)
    return _out(farmer, user)


@router.get("/{farmer_id}", response_model=FarmerListItem)
def get_farmer(farmer_id: str, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _list_item(get_owned(db, models.Farmer, farmer_id, user, "Farmer"), user)


@router.patch("/{farmer_id}", response_model=FarmerOut)
def update_farmer(
    farmer_id: str,
    payload: FarmerUpdate,
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    farmer = get_owned(db, models.Farmer, farmer_id, user, "Farmer")
    if farmer.anonymised_at:
        raise HTTPException(status_code=409, detail="This farmer's personal details were removed and can't be edited")
    for key, value in payload.model_dump(exclude_unset=True).items():
        if key == "national_id_number" and isinstance(value, str) and value.startswith(MASK):
            continue  # the masked value came back from an edit form: keep the real one
        setattr(farmer, key, value)
    db.commit()
    db.refresh(farmer)
    return _out(farmer, user)


@router.post("/{farmer_id}/consent", response_model=FarmerOut)
def record_consent(farmer_id: str, payload: ConsentIn, user: models.User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    """Records that the farmer agreed to their data being collected and
    shared with buyers, and how (signed form, thumbprint...)."""
    farmer = get_owned(db, models.Farmer, farmer_id, user, "Farmer")
    if farmer.anonymised_at:
        raise HTTPException(status_code=409, detail="This farmer's personal details were removed")
    _set_consent(farmer, payload.method, payload.given_at, user)
    db.commit()
    db.refresh(farmer)
    return _out(farmer, user)


@router.post("/{farmer_id}/consent/withdraw", response_model=FarmerOut)
def withdraw_consent(farmer_id: str, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The farmer has withdrawn consent. The record stays (with the date) so
    it's clear what was collected while consent was in place."""
    farmer = get_owned(db, models.Farmer, farmer_id, user, "Farmer")
    if not farmer.consent_given_at or farmer.consent_withdrawn_at:
        raise HTTPException(status_code=409, detail="There's no active consent to withdraw")
    farmer.consent_withdrawn_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(farmer)
    return _out(farmer, user)


def _declared_shipment_refs(db: Session, farmer: models.Farmer) -> list[str]:
    """Declared shipments that include this farmer's farms. Their evidence
    is frozen and must be kept for five years under the EUDR."""
    rows = (
        db.query(models.Shipment.reference)
        .join(models.ShipmentDeclaration, models.ShipmentDeclaration.shipment_id == models.Shipment.id)
        .join(models.ShipmentBatch, models.ShipmentBatch.shipment_id == models.Shipment.id)
        .join(models.BatchInput, models.BatchInput.batch_id == models.ShipmentBatch.batch_id)
        .join(models.CollectionEvent, models.CollectionEvent.id == models.BatchInput.collection_event_id)
        .join(models.Farm, models.Farm.id == models.CollectionEvent.farm_id)
        .filter(models.Farm.farmer_id == farmer.id)
        .distinct()
        .all()
    )
    return [r[0] or "" for r in rows]


@router.get("/{farmer_id}/export")
def export_farmer(farmer_id: str, user: models.User = Depends(require("personal_data.manage")),
                  db: Session = Depends(get_db)):
    """Everything held about one farmer, for a data access request."""
    farmer = get_owned(db, models.Farmer, farmer_id, user, "Farmer")
    farms = []
    for fm in farmer.farms or []:
        farms.append({
            "id": str(fm.id),
            "name": fm.name,
            "area_hectares": fm.area_hectares,
            "boundary": to_shape(fm.polygon).__geo_interface__ if fm.polygon is not None else None,
            "harvests": [{"date": h.harvest_date.isoformat() if getattr(h, "harvest_date", None) else None,
                          "quantity_kg": h.quantity_kg} for h in fm.harvests or []],
            "collections": [{"date": c.collected_at.isoformat() if getattr(c, "collected_at", None) else None,
                             "weight_kg": c.weight_kg} for c in fm.collection_events or []],
        })
    docs = (db.query(models.Document)
            .filter(models.Document.organization_id == user.organization_id,
                    models.Document.linked_to_type == models.LinkedEntityType.FARMER,
                    models.Document.linked_to_id == str(farmer.id))
            .all())
    body = {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "exported_by": user.name,
        "farmer": {
            "id": str(farmer.id),
            "full_name": farmer.full_name,
            "phone_number": farmer.phone_number,
            "national_id_number": farmer.national_id_number,
            "community": farmer.community,
            "state": farmer.state,
            "your_code": farmer.external_ref,
            "registered_at": farmer.created_at.isoformat() if farmer.created_at else None,
            "consent": {
                "method": models.CONSENT_METHODS.get(farmer.consent_method or "", farmer.consent_method),
                "given_at": farmer.consent_given_at.isoformat() if farmer.consent_given_at else None,
                "recorded_by": farmer.consent_recorded_by_name,
                "withdrawn_at": farmer.consent_withdrawn_at.isoformat() if farmer.consent_withdrawn_at else None,
            },
        },
        "farms": farms,
        "documents": [{"type": getattr(d.document_type, "value", d.document_type), "file": d.original_filename,
                       "uploaded_at": d.uploaded_at.isoformat() if getattr(d, "uploaded_at", None) else None}
                      for d in docs],
        "declared_shipments": _declared_shipment_refs(db, farmer),
    }
    audit.record(db, "farmer.exported", f"Exported the data held on farmer {str(farmer.id)[:8]}", actor=user,
                 entity_type="farmer", entity_id=str(farmer.id))
    db.commit()
    return JSONResponse(body, headers={"Content-Disposition": f'attachment; filename="farmer-{str(farmer.id)[:8]}.json"',
                                       "Cache-Control": "no-store"})


@router.post("/{farmer_id}/anonymise", response_model=FarmerOut)
def anonymise_farmer(farmer_id: str, user: models.User = Depends(require("personal_data.manage")),
                     db: Session = Depends(get_db)):
    """Removes a farmer's name, phone number and ID number on request.
    Farm boundaries, quantities and community stay: they are the evidence
    behind shipments, which the EUDR requires to be kept for five years,
    and on their own no longer identify the person."""
    farmer = get_owned(db, models.Farmer, farmer_id, user, "Farmer")
    if farmer.anonymised_at:
        raise HTTPException(status_code=409, detail="Already removed")
    short = str(farmer.id)[:8]
    db.info["audit_disabled"] = True  # the change itself must not copy the old details into the log
    farmer.full_name = f"Removed farmer {short}"
    farmer.phone_number = None
    farmer.national_id_number = None
    farmer.anonymised_at = datetime.now(timezone.utc)
    if farmer.consent_given_at and not farmer.consent_withdrawn_at:
        farmer.consent_withdrawn_at = farmer.anonymised_at
    db.flush()
    db.info["audit_disabled"] = False
    audit.record(db, "farmer.anonymised", f"Removed the personal details of farmer {short} on request", actor=user,
                 entity_type="farmer", entity_id=str(farmer.id))
    db.commit()
    db.refresh(farmer)
    return _out(farmer, user)
