import json

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.permissions import writes_require
from app.auth import get_current_user, get_owned
from app.database import get_db
from app.models import core as models
from app.schemas.core import ShipmentCreate, ShipmentListItem, ShipmentOut, ShipmentUpdate
from app.services.eu_geojson import check_feature_collection, to_eu_upload
from app.services.evidence_pack import build_evidence_pack, build_geojson

router = APIRouter(prefix="/api/v1/shipments", tags=["shipments"], dependencies=[writes_require("supply_chain.write")])


def _latest(shipment: models.Shipment):
    return max(shipment.assessments, key=lambda a: a.computed_at, default=None)


def _live_declaration(db: Session, shipment_id) -> models.ShipmentDeclaration | None:
    return (
        db.query(models.ShipmentDeclaration)
        .filter(models.ShipmentDeclaration.shipment_id == shipment_id, models.ShipmentDeclaration.withdrawn_at.is_(None))
        .first()
    )


def _live_declarations(db: Session, shipment_ids: list) -> dict[str, models.ShipmentDeclaration]:
    if not shipment_ids:
        return {}
    rows = (
        db.query(models.ShipmentDeclaration)
        .filter(models.ShipmentDeclaration.shipment_id.in_(shipment_ids), models.ShipmentDeclaration.withdrawn_at.is_(None))
        .all()
    )
    return {str(d.shipment_id): d for d in rows}


def _list_item(s: models.Shipment, declaration: models.ShipmentDeclaration | None = None) -> ShipmentListItem:
    latest = _latest(s)
    return ShipmentListItem(
        **ShipmentOut.model_validate(s).model_dump(),
        status="declared" if declaration else "draft",
        declared_at=declaration.declared_at if declaration else None,
        dds_reference=declaration.dds_reference if declaration else None,
        created_at=s.created_at,
        batch_count=len(s.batch_links),
        net_mass_kg=round(sum(l.batch.output_kg for l in s.batch_links if l.batch), 3),
        latest_score=latest.readiness_score if latest else None,
        is_blocked=latest.is_blocked if latest else None,
        last_assessed_at=latest.computed_at if latest else None,
        open_findings=sum(1 for f in latest.findings if f.status != models.FindingStatus.WAIVED) if latest else 0,
    )


def _query(db: Session):
    return db.query(models.Shipment).options(
        selectinload(models.Shipment.batch_links).selectinload(models.ShipmentBatch.batch),
        selectinload(models.Shipment.assessments).selectinload(models.ComplianceAssessment.findings),
    )


def _commit(db: Session):
    """The database refuses a batch in two shipments (migration 0003), which
    catches two requests racing past _check_batches at the same moment."""
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=422, detail="A batch can only ship once; one of these batches was just added to another shipment")


def _check_batches(db: Session, batch_ids: list[str], user: models.User, shipment_id: str | None = None):
    for batch_id in batch_ids:
        batch = get_owned(db, models.Batch, batch_id, user, "Batch")
        if batch.status != "open":
            raise HTTPException(
                status_code=422,
                detail=(f"Batch {batch.label or batch_id} was split, merged or processed into new batches; ship those instead"
                        if batch.status == "consumed" else
                        f"Batch {batch.label or batch_id} is being handed to another company; wait for them to answer or cancel"),
            )
        other = [str(l.shipment_id) for l in batch.shipment_links if str(l.shipment_id) != str(shipment_id)]
        if other:
            raise HTTPException(
                status_code=422,
                detail=f"Batch {batch_id} is already in another shipment — a batch can only ship once",
            )


@router.get("", response_model=list[ShipmentListItem])
def list_shipments(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        _query(db)
        .filter(models.Shipment.organization_id == user.organization_id)
        .order_by(models.Shipment.created_at.desc())
        .all()
    )
    declared = _live_declarations(db, [s.id for s in rows])
    return [_list_item(s, declared.get(str(s.id))) for s in rows]


@router.post("", response_model=ShipmentOut, status_code=status.HTTP_201_CREATED)
def create_shipment(payload: ShipmentCreate, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    _check_batches(db, payload.batch_ids, user)
    shipment = models.Shipment(
        organization_id=user.organization_id,
        destination_country=payload.destination_country,
        buyer_name=payload.buyer_name,
        reference=payload.reference,
        commodity=payload.commodity or "cocoa",
        hs_code=payload.hs_code or "1801",
    )
    db.add(shipment)
    db.flush()
    for batch_id in payload.batch_ids:
        db.add(models.ShipmentBatch(shipment_id=shipment.id, batch_id=batch_id))
    _commit(db)
    db.refresh(shipment)
    return shipment


@router.get("/{shipment_id}", response_model=ShipmentListItem)
def get_shipment(shipment_id: str, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    get_owned(db, models.Shipment, shipment_id, user, "Shipment")
    return _list_item(_query(db).filter(models.Shipment.id == shipment_id).one(), _live_declaration(db, shipment_id))


@router.patch("/{shipment_id}", response_model=ShipmentListItem)
def update_shipment(
    shipment_id: str,
    payload: ShipmentUpdate,
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    shipment = get_owned(db, models.Shipment, shipment_id, user, "Shipment")
    if _live_declaration(db, shipment_id) is not None:
        raise HTTPException(
            status_code=409,
            detail="This shipment has been declared and is locked. An admin can withdraw the declaration to amend it.",
        )
    for key in ("destination_country", "buyer_name", "reference", "commodity", "hs_code"):
        value = getattr(payload, key)
        if value is not None:
            setattr(shipment, key, value)
    _check_batches(db, payload.add_batch_ids, user, shipment_id)
    existing = {str(l.batch_id) for l in shipment.batch_links}
    for batch_id in payload.add_batch_ids:
        if batch_id not in existing:
            db.add(models.ShipmentBatch(shipment_id=shipment.id, batch_id=batch_id))
    for link in list(shipment.batch_links):
        if str(link.batch_id) in set(payload.remove_batch_ids):
            db.delete(link)
    _commit(db)
    db.expire_all()
    return _list_item(_query(db).filter(models.Shipment.id == shipment_id).one(), None)


def _declaration_meta(d: models.ShipmentDeclaration) -> dict:
    return {
        "version": d.version,
        "declared_at": d.declared_at.isoformat() if d.declared_at else None,
        "declared_by": d.declared_by_name,
        "dds_reference": d.dds_reference,
        "dds_verification_number": d.dds_verification_number,
        "note": "Frozen copy: the evidence exactly as it stood when the shipment was declared.",
    }


@router.get("/{shipment_id}/evidence-pack")
def evidence_pack(
    shipment_id: str,
    live: bool = Query(default=False, description="On a declared shipment, build from today's data instead of the frozen copy"),
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Full JSON evidence bundle for the EU buyer. Once the shipment is
    declared, this is the frozen copy made at declaration."""
    shipment = get_owned(db, models.Shipment, shipment_id, user, "Shipment")
    declaration = _live_declaration(db, shipment_id)
    if declaration is not None and not live:
        return {**declaration.evidence_pack, "declaration": _declaration_meta(declaration)}
    return build_evidence_pack(shipment, db)


@router.get("/{shipment_id}/geolocation.geojson")
def geolocation_geojson(
    shipment_id: str,
    format: str = Query(default="eu", pattern="^(eu|full)$",
                        description="eu: plain file to upload to the EU Information System; full: with our farm ids, kg and screening"),
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Plot geolocation for the DDS, as a downloadable GeoJSON file (the
    frozen copy once the shipment is declared)."""
    shipment = get_owned(db, models.Shipment, shipment_id, user, "Shipment")
    return geojson_response(shipment, _geo_for(db, shipment), format)


def _geo_for(db: Session, shipment: models.Shipment) -> dict:
    declaration = _live_declaration(db, shipment.id)
    return declaration.geojson if declaration is not None else build_geojson(shipment, db)


def geojson_response(shipment: models.Shipment, geo: dict, format: str = "eu") -> Response:
    body = json.dumps(to_eu_upload(geo) if format == "eu" else geo, indent=2)
    name = (shipment.reference or str(shipment.id)[:8]).replace(" ", "_").replace('"', "")
    suffix = "eu_upload" if format == "eu" else "plots"
    return Response(
        content=body,
        media_type="application/geo+json",
        headers={"Content-Disposition": f'attachment; filename="{name}_{suffix}.geojson"'},
    )


@router.get("/{shipment_id}/geolocation/check")
def geolocation_check(shipment_id: str, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Checks the EU upload file against the EU Information System's GeoJSON
    rules (closed shapes, no holes or crossings, 6 decimals, property names,
    25 MB), so problems show up here and not when the importer files."""
    shipment = get_owned(db, models.Shipment, shipment_id, user, "Shipment")
    upload = to_eu_upload(_geo_for(db, shipment))
    report = check_feature_collection(upload, len(json.dumps(upload, indent=2).encode("utf-8")))
    # Name the farms: the upload file itself carries no farm ids
    full = _geo_for(db, shipment).get("features", [])
    for issue in report.errors + report.warnings:
        if issue.feature is not None and issue.feature < len(full):
            props = full[issue.feature].get("properties") or {}
            issue.farm_id, issue.farm_name = props.get("FarmId"), props.get("FarmName")
    return report.to_dict()
