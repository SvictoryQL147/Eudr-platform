"""Due diligence statements that cover many declared shipments.

A statement filed in the EU Information System (usually by the EU importer)
can cover several shipments, up to the quantity it declares and for no more
than 12 months after it was submitted (Commission EUDR FAQ 5.19). Ala Trace
records the statement and counts declared shipments against it. It never files
anything with the EU and never calls a shipment compliant.

Reading is open to every member of the organisation; recording, allocating,
releasing and withdrawing need compliance.review (admins and reviewers).
"""
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import get_current_user, get_owned
from app.database import get_db
from app.models import core as models
from app.permissions import require
from app.schemas.dds import (
    DdsAllocationCreate,
    DdsAllocationOut,
    DdsAllocationRelease,
    DdsStatementCreate,
    DdsStatementDetail,
    DdsStatementOut,
    DdsWithdraw,
)

router = APIRouter(prefix="/api/v1/dds-statements", tags=["due diligence statements"])

# A statement is "expiring" in its last 30 days or once 90% of it is used.
EXPIRING_DAYS = 30
EXPIRING_SHARE = 0.9
KG_TOLERANCE = 0.001


def _allocated_kg(db: Session, statement_id) -> float:
    total = (
        db.query(func.coalesce(func.sum(models.DdsAllocation.quantity_kg), 0))
        .filter(models.DdsAllocation.dds_statement_id == statement_id, models.DdsAllocation.released_at.is_(None))
        .scalar()
    )
    return round(float(total or 0), 3)


def _state(s: models.DdsStatement, allocated: float, today: date) -> str:
    if s.withdrawn_at is not None:
        return "withdrawn"
    if today > s.covers_until:
        return "expired"
    if allocated >= float(s.declared_quantity_kg) - KG_TOLERANCE:
        return "exhausted"
    if (s.covers_until - today).days <= EXPIRING_DAYS or allocated >= EXPIRING_SHARE * float(s.declared_quantity_kg):
        return "expiring"
    return "active"


def _out(db: Session, s: models.DdsStatement, today: date | None = None) -> DdsStatementOut:
    today = today or date.today()
    allocated = _allocated_kg(db, s.id)
    live = [a for a in s.allocations if a.released_at is None]
    return DdsStatementOut(
        id=str(s.id), reference_number=s.reference_number, verification_number=s.verification_number,
        operator_name=s.operator_name, operator_role=s.operator_role, commodity=s.commodity,
        declared_quantity_kg=float(s.declared_quantity_kg), allocated_kg=allocated,
        remaining_kg=round(max(float(s.declared_quantity_kg) - allocated, 0.0), 3),
        submitted_on=s.submitted_on, covers_until=s.covers_until,
        days_left=max((s.covers_until - today).days, 0), state=_state(s, allocated, today),
        shipment_count=len({str(a.shipment_id) for a in live}), notes=s.notes,
        created_by_name=s.created_by_name, created_at=s.created_at, withdrawn_at=s.withdrawn_at,
        withdrawn_by_name=s.withdrawn_by_name, withdrawn_reason=s.withdrawn_reason,
    )


def _allocation_out(db: Session, a: models.DdsAllocation) -> DdsAllocationOut:
    shipment = db.get(models.Shipment, a.shipment_id)
    declaration = db.get(models.ShipmentDeclaration, a.shipment_declaration_id)
    return DdsAllocationOut(
        id=str(a.id), shipment_id=str(a.shipment_id), shipment_reference=shipment.reference if shipment else None,
        shipment_declaration_id=str(a.shipment_declaration_id),
        declaration_version=declaration.version if declaration else None, quantity_kg=float(a.quantity_kg),
        created_by_name=a.created_by_name, created_at=a.created_at, released_at=a.released_at,
        released_by_name=a.released_by_name, released_reason=a.released_reason,
    )


def _detail(db: Session, s: models.DdsStatement) -> DdsStatementDetail:
    return DdsStatementDetail(**_out(db, s).model_dump(), allocations=[_allocation_out(db, a) for a in s.allocations])


def _locked_statement(db: Session, statement_id: str, user: models.User) -> models.DdsStatement:
    """Load the statement for a write, holding a row lock so two people
    allocating at once can't together exceed its quantity."""
    s = get_owned(db, models.DdsStatement, statement_id, user, "Statement")
    db.query(models.DdsStatement).filter(models.DdsStatement.id == s.id).with_for_update().one()
    return s


def _net_mass_kg(shipment: models.Shipment) -> float:
    return round(sum(float(l.batch.output_kg or 0) for l in shipment.batch_links if l.batch), 3)


@router.get("", response_model=list[DdsStatementOut])
def list_statements(
    state: str | None = Query(default=None, description="active, expiring, exhausted, expired or withdrawn"),
    user: models.User = Depends(get_current_user), db: Session = Depends(get_db),
):
    rows = (db.query(models.DdsStatement).filter(models.DdsStatement.organization_id == user.organization_id)
            .order_by(models.DdsStatement.submitted_on.desc(), models.DdsStatement.created_at.desc()).all())
    out = [_out(db, s) for s in rows]
    return [o for o in out if state is None or o.state == state]


@router.post("", response_model=DdsStatementDetail, status_code=status.HTTP_201_CREATED)
def create_statement(payload: DdsStatementCreate, user: models.User = Depends(require("compliance.review")),
                     db: Session = Depends(get_db)):
    s = models.DdsStatement(
        organization_id=user.organization_id, reference_number=payload.reference_number,
        verification_number=payload.verification_number, operator_name=payload.operator_name,
        operator_role=payload.operator_role, commodity=payload.commodity,
        declared_quantity_kg=payload.declared_quantity_kg, submitted_on=payload.submitted_on,
        covers_until=payload.covers_until, notes=payload.notes,
        created_by_user_id=user.id, created_by_name=user.name,
    )
    db.add(s)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"Statement {payload.reference_number} is already recorded")
    db.commit()
    db.refresh(s)
    return _detail(db, s)


@router.get("/{statement_id}", response_model=DdsStatementDetail)
def get_statement(statement_id: str, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _detail(db, get_owned(db, models.DdsStatement, statement_id, user, "Statement"))


@router.post("/{statement_id}/withdraw", response_model=DdsStatementDetail)
def withdraw_statement(statement_id: str, payload: DdsWithdraw, user: models.User = Depends(require("compliance.review")),
                       db: Session = Depends(get_db)):
    """Marks a statement as withdrawn (for example, the importer withdrew or
    replaced it). Its allocations stay on record; nothing more can be added."""
    s = _locked_statement(db, statement_id, user)
    if s.withdrawn_at is not None:
        raise HTTPException(status_code=409, detail="This statement is already withdrawn")
    s.withdrawn_at = datetime.now(timezone.utc)
    s.withdrawn_by_name = user.name
    s.withdrawn_reason = payload.reason.strip()
    db.commit()
    db.refresh(s)
    return _detail(db, s)


@router.post("/{statement_id}/allocations", response_model=DdsStatementDetail, status_code=status.HTTP_201_CREATED)
def allocate_shipment(statement_id: str, payload: DdsAllocationCreate,
                      user: models.User = Depends(require("compliance.review")), db: Session = Depends(get_db)):
    """Counts a declared shipment against the statement. The shipment must be
    declared (its evidence frozen) and the statement current, for the same
    commodity, with enough quantity left."""
    s = _locked_statement(db, statement_id, user)
    today = date.today()
    if s.withdrawn_at is not None:
        raise HTTPException(status_code=409, detail="This statement has been withdrawn")
    if today > s.covers_until:
        raise HTTPException(status_code=409, detail=f"This statement's period ended on {s.covers_until.isoformat()}")

    shipment = get_owned(db, models.Shipment, payload.shipment_id, user, "Shipment")
    declaration = (db.query(models.ShipmentDeclaration)
                   .filter(models.ShipmentDeclaration.shipment_id == shipment.id,
                           models.ShipmentDeclaration.withdrawn_at.is_(None)).first())
    if declaration is None:
        raise HTTPException(status_code=422, detail="Declare this shipment first, so its evidence is frozen")
    if (shipment.commodity or "").lower() != s.commodity.lower():
        raise HTTPException(status_code=422,
                            detail=f"This statement covers {s.commodity}; the shipment is {shipment.commodity}")
    if declaration.dds_reference and declaration.dds_reference != s.reference_number:
        raise HTTPException(status_code=409,
                            detail=f"This shipment's declaration already carries DDS reference {declaration.dds_reference}")

    net_mass = _net_mass_kg(shipment)
    elsewhere = float(db.query(func.coalesce(func.sum(models.DdsAllocation.quantity_kg), 0))
                      .filter(models.DdsAllocation.shipment_declaration_id == declaration.id,
                              models.DdsAllocation.released_at.is_(None)).scalar() or 0)
    unallocated = round(net_mass - elsewhere, 3)
    quantity = round(payload.quantity_kg if payload.quantity_kg is not None else unallocated, 3)
    if quantity <= 0:
        raise HTTPException(status_code=422, detail="All of this shipment's net mass is already counted against a statement")
    if quantity > unallocated + KG_TOLERANCE:
        raise HTTPException(status_code=422,
                            detail=f"Only {unallocated:,.3f} kg of this shipment is not yet counted against a statement")
    remaining = round(float(s.declared_quantity_kg) - _allocated_kg(db, s.id), 3)
    if quantity > remaining + KG_TOLERANCE:
        raise HTTPException(status_code=422,
                            detail=f"This statement has {max(remaining, 0):,.3f} kg left; record a new statement for the rest")

    db.add(models.DdsAllocation(
        organization_id=user.organization_id, dds_statement_id=s.id, shipment_declaration_id=declaration.id,
        shipment_id=shipment.id, quantity_kg=quantity, created_by_name=user.name,
    ))
    # Existing screens and the evidence pack read the reference from the
    # declaration; fill it in (the declaration lock allows adding references).
    if not declaration.dds_reference:
        declaration.dds_reference = s.reference_number
        if s.verification_number and not declaration.dds_verification_number:
            declaration.dds_verification_number = s.verification_number
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="This shipment is already counted against this statement")
    db.commit()
    db.refresh(s)
    return _detail(db, s)


@router.post("/{statement_id}/allocations/{allocation_id}/release", response_model=DdsStatementDetail)
def release_allocation(statement_id: str, allocation_id: str, payload: DdsAllocationRelease,
                       user: models.User = Depends(require("compliance.review")), db: Session = Depends(get_db)):
    """Stops counting a shipment against the statement (for example, it was
    entered against the wrong one). The allocation stays on record."""
    s = _locked_statement(db, statement_id, user)
    a = next((x for x in s.allocations if str(x.id) == allocation_id), None)
    if a is None:
        raise HTTPException(status_code=404, detail=f"Allocation {allocation_id} not found")
    if a.released_at is not None:
        raise HTTPException(status_code=409, detail="This allocation is already released")
    a.released_at = datetime.now(timezone.utc)
    a.released_by_name = user.name
    a.released_reason = payload.reason.strip()
    # Take the reference back off the declaration if it came from this
    # statement, so the shipment can be counted against the right one.
    declaration = db.get(models.ShipmentDeclaration, a.shipment_declaration_id)
    if declaration is not None and declaration.withdrawn_at is None and declaration.dds_reference == s.reference_number:
        declaration.dds_reference = None
        if declaration.dds_verification_number == s.verification_number:
            declaration.dds_verification_number = None
    db.commit()
    db.refresh(s)
    return _detail(db, s)
