"""Batch transformations and custody transfers between companies.

Transformations (split, merge, process) fully consume their input batches
and create output batches. Mass balance is exact: what went in equals what
came out plus the recorded loss, and the loss can't be negative. Output
batches carry batch_inputs rows pointing at the original collections, with
kilos attributed in proportion, so the walk from shipment back to farm
(compliance checks, evidence pack, GeoJSON) works unchanged.

Custody transfers hand a whole open batch to a company the sender supplies.
The batch is locked until the receiver weighs and accepts it, rejects it, or
the sender cancels. Receiving more than was sent is refused; less becomes a
transit-loss transformation owned by the receiver.
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.auth import get_current_user, get_owned
from app.database import get_db
from app.models import core as models
from app.permissions import require
from app.schemas.organizations import PartnerOut
from app.services import audit

router = APIRouter(prefix="/api/v1", tags=["custody"])
EPS = 0.001
T = models.CustodyTransfer
REL = models.OrganizationRelationship


# --- Schemas ---------------------------------------------------------------------


class OutputIn(BaseModel):
    output_kg: float = Field(gt=0)
    label: str | None = Field(default=None, max_length=64)


class TransformIn(BaseModel):
    kind: str
    input_batch_ids: list[str] = Field(min_length=1, max_length=50)
    outputs: list[OutputIn] = Field(min_length=1, max_length=50)
    loss_kg: float = Field(default=0, ge=0)
    note: str | None = Field(default=None, max_length=1000)

    @field_validator("kind")
    @classmethod
    def _kind(cls, v):
        if v not in ("split", "merge", "process"):
            raise ValueError("kind is split, merge or process")
        return v


class LineageBatch(BaseModel):
    id: str
    label: str | None = None
    quantity_kg: float
    status: str | None = None
    visible: bool = True


class TransformationOut(BaseModel):
    id: str
    kind: str
    input_kg: float
    output_kg: float
    loss_kg: float
    loss_percent: float
    note: str | None = None
    created_by_name: str
    created_at: datetime | None = None
    inputs: list[LineageBatch]
    outputs: list[LineageBatch]


class TransferIn(BaseModel):
    to_organization_id: str = Field(min_length=1, max_length=64)
    note: str | None = Field(default=None, max_length=1000)


class AcceptIn(BaseModel):
    received_kg: float = Field(gt=0)
    note: str | None = Field(default=None, max_length=1000)


class RejectIn(BaseModel):
    note: str = Field(min_length=3, max_length=1000)


class TransferOut(BaseModel):
    id: str
    batch_id: str
    batch_label: str | None = None
    direction: str  # outgoing | incoming
    partner: PartnerOut
    sent_kg: float
    received_kg: float | None = None
    status: str
    note: str | None = None
    proposed_by_name: str
    proposed_at: datetime | None = None
    responded_by_name: str | None = None
    responded_at: datetime | None = None
    response_note: str | None = None
    received_batch_id: str | None = None
    farm_count: int = 0


class LineageOut(BaseModel):
    batch_id: str
    made_by: TransformationOut | None = None
    used_in: TransformationOut | None = None
    transfers: list[TransferOut]


# --- Helpers -----------------------------------------------------------------------


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _r(x: float) -> float:
    return round(float(x), 3)


def _partner(org: models.Organization) -> PartnerOut:
    return PartnerOut(id=str(org.id), name=org.name, organization_type=org.organization_type,
                      organization_type_label=models.ORGANIZATION_TYPES.get(org.organization_type, org.organization_type),
                      country_code=org.country_code, verification_status=org.verification_status)


def _attribution(batch: models.Batch) -> dict[str, float]:
    """kg per collection event inside a batch (original or derived rows)."""
    out: dict[str, float] = {}
    for bi in batch.inputs:
        out[str(bi.collection_event_id)] = out.get(str(bi.collection_event_id), 0.0) + float(bi.quantity_kg)
    return out


def _split_attribution(pool: dict[str, float], targets: list[float]) -> list[dict[str, float]]:
    """Share the pooled collection kilos across output batches so each
    output's rows sum exactly to its own weight, in proportion."""
    total_in = sum(pool.values())
    shares = []
    for target in targets:
        if total_in <= 0:
            shares.append({})
            continue
        rows = {ce: _r(kg * target / total_in) for ce, kg in pool.items()}
        rows = {ce: kg for ce, kg in rows.items() if kg > 0}
        drift = _r(target - sum(rows.values()))
        if rows and abs(drift) >= EPS / 2:
            biggest = max(rows, key=rows.get)
            rows[biggest] = _r(rows[biggest] + drift)
        shares.append(rows)
    return shares


def transform(db: Session, org_id: str, actor, kind: str, inputs: list[models.Batch], outputs: list[OutputIn],
              loss_kg: float, note: str | None, origin: str = "transformation") -> tuple[models.BatchTransformation, list[models.Batch]]:
    """The one place batches are consumed and created from other batches."""
    in_kg = _r(sum(b.output_kg for b in inputs))
    out_kg = _r(sum(o.output_kg for o in outputs))
    loss = _r(loss_kg)
    if abs(in_kg - out_kg - loss) >= EPS:
        raise HTTPException(status_code=422, detail=(
            f"The weights don't balance: {in_kg:g} kg went in, but outputs ({out_kg:g} kg) plus loss ({loss:g} kg) "
            f"come to {_r(out_kg + loss):g} kg."))
    pool: dict[str, float] = {}
    for b in inputs:
        for ce, kg in _attribution(b).items():
            pool[ce] = pool.get(ce, 0.0) + kg
    t = models.BatchTransformation(organization_id=org_id, kind=kind, input_kg=in_kg, output_kg=out_kg, loss_kg=loss,
                                   note=(note or "").strip() or None, created_by_user_id=str(actor.id),
                                   created_by_name=actor.name)
    db.add(t)
    db.flush()
    for b in inputs:
        b.status = "consumed"
        db.add(models.BatchLineage(transformation_id=t.id, batch_id=b.id, role="input", quantity_kg=_r(b.output_kg)))
    made = []
    source = str(inputs[0].id) if len(inputs) == 1 else None
    for o, rows in zip(outputs, _split_attribution(pool, [o.output_kg for o in outputs])):
        child = models.Batch(organization_id=org_id, output_kg=_r(o.output_kg), label=(o.label or "").strip() or None,
                             origin=origin, status="open")
        db.add(child)
        db.flush()
        for ce, kg in rows.items():
            # For a merge the rows point at the first parent holding that collection.
            parent = source or next((str(b.id) for b in inputs if ce in _attribution(b)), str(inputs[0].id))
            db.add(models.BatchInput(batch_id=child.id, collection_event_id=ce, quantity_kg=kg, derived_from_batch_id=parent))
        db.add(models.BatchLineage(transformation_id=t.id, batch_id=child.id, role="output", quantity_kg=_r(o.output_kg)))
        made.append(child)
    db.flush()
    return t, made


def _usable(db: Session, batch_id: str, user, label="Batch") -> models.Batch:
    b = get_owned(db, models.Batch, batch_id, user, label)
    if b.status == "consumed":
        raise HTTPException(status_code=422, detail=f"Batch {b.label or b.id} was already split, merged or processed")
    if b.status == "in_transfer":
        raise HTTPException(status_code=422, detail=f"Batch {b.label or b.id} is being handed to another company")
    if b.shipment_links:
        raise HTTPException(status_code=422, detail=f"Batch {b.label or b.id} is in a shipment; remove it from the shipment first")
    return b


def _transformation_out(db: Session, t: models.BatchTransformation, viewer_org: str) -> TransformationOut:
    rows = db.query(models.BatchLineage).filter(models.BatchLineage.transformation_id == t.id).all()

    def item(row):
        b = db.get(models.Batch, row.batch_id)
        mine = b is not None and str(b.organization_id) == viewer_org
        return LineageBatch(id=str(row.batch_id), label=b.label if b else None, quantity_kg=float(row.quantity_kg),
                            status=b.status if mine else None, visible=mine)

    return TransformationOut(
        id=str(t.id), kind=t.kind, input_kg=float(t.input_kg), output_kg=float(t.output_kg), loss_kg=float(t.loss_kg),
        loss_percent=round(100 * float(t.loss_kg) / float(t.input_kg), 2) if float(t.input_kg) else 0.0,
        note=t.note, created_by_name=t.created_by_name, created_at=t.created_at,
        inputs=[item(r) for r in rows if r.role == "input"], outputs=[item(r) for r in rows if r.role == "output"])


def _transfer_out(db: Session, x: T, viewer_org: str) -> TransferOut:
    outgoing = str(x.from_organization_id) == viewer_org
    partner = db.get(models.Organization, x.to_organization_id if outgoing else x.from_organization_id)
    b = db.get(models.Batch, x.batch_id)
    farms = {str(bi.collection_event.farm_id) for bi in (b.inputs if b else []) if bi.collection_event}
    return TransferOut(
        id=str(x.id), batch_id=str(x.batch_id), batch_label=b.label if b else None,
        direction="outgoing" if outgoing else "incoming", partner=_partner(partner), sent_kg=float(x.sent_kg),
        received_kg=float(x.received_kg) if x.received_kg is not None else None, status=x.status, note=x.note,
        proposed_by_name=x.proposed_by_name, proposed_at=x.proposed_at, responded_by_name=x.responded_by_name,
        responded_at=x.responded_at, response_note=x.response_note,
        received_batch_id=str(x.received_batch_id) if x.received_batch_id else None, farm_count=len(farms))


def _record_both(db: Session, x: T, action: str, summaries: dict[str, str], actor) -> None:
    for org_id, summary in summaries.items():
        audit.record(db, action, summary, actor=actor, entity_type="batch", entity_id=str(x.batch_id),
                     organization_id=org_id)


def _lock(db: Session, ids: list[str]) -> None:
    try:
        db.query(models.Batch).filter(models.Batch.id.in_(sorted(set(ids)))).with_for_update().all()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=404, detail="Batch not found")


# --- Transformations ----------------------------------------------------------------


@router.post("/batches/transform", response_model=TransformationOut, status_code=status.HTTP_201_CREATED)
def transform_batches(payload: TransformIn, user: models.User = Depends(require("supply_chain.write")),
                      db: Session = Depends(get_db)):
    """Split one batch, merge several, or record processing (drying,
    fermenting, cleaning) with its weight loss."""
    ids = list(dict.fromkeys(payload.input_batch_ids))
    if len(ids) != len(payload.input_batch_ids):
        raise HTTPException(status_code=422, detail="A batch is listed twice")
    shape = {"split": (len(ids) == 1 and len(payload.outputs) >= 2, "A split takes one batch and makes two or more"),
             "merge": (len(ids) >= 2 and len(payload.outputs) == 1, "A merge takes two or more batches and makes one"),
             "process": (len(ids) == 1 and len(payload.outputs) == 1, "Processing takes one batch and makes one")}
    ok, message = shape[payload.kind]
    if not ok:
        raise HTTPException(status_code=422, detail=message)
    _lock(db, ids)
    inputs = [_usable(db, i, user) for i in ids]
    t, made = transform(db, str(user.organization_id), user, payload.kind, inputs, payload.outputs,
                        payload.loss_kg, payload.note)
    verb = {"split": "Split", "merge": "Merged", "process": "Processed"}[payload.kind]
    audit.record(db, f"batch.{payload.kind}",
                 f"{verb} {len(inputs)} batch{'es' if len(inputs) > 1 else ''} ({float(t.input_kg):g} kg) into "
                 f"{len(made)} ({float(t.output_kg):g} kg), loss {float(t.loss_kg):g} kg",
                 actor=user, entity_type="batch", entity_id=str(made[0].id))
    db.commit()
    return _transformation_out(db, t, str(user.organization_id))


@router.get("/batches/{batch_id}/lineage", response_model=LineageOut)
def batch_lineage(batch_id: str, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Where this batch came from and what it became. A transferred batch
    stays readable for the company that sent it, through its transfers."""
    org_id = str(user.organization_id)
    b = db.get(models.Batch, batch_id) if batch_id else None
    sent = (db.query(T).filter(T.batch_id == batch_id, T.from_organization_id == org_id).first()
            if b is not None else None)
    if b is None or (str(b.organization_id) != org_id and sent is None):
        raise HTTPException(status_code=404, detail="Batch not found")
    made_by = used_in = None
    for row in db.query(models.BatchLineage).filter(models.BatchLineage.batch_id == batch_id).all():
        t = db.get(models.BatchTransformation, row.transformation_id)
        if str(t.organization_id) != org_id and sent is None:
            continue
        if row.role == "output":
            made_by = _transformation_out(db, t, org_id)
        else:
            used_in = _transformation_out(db, t, org_id)
    transfers = (db.query(T).filter(T.batch_id == batch_id,
                                    or_(T.from_organization_id == org_id, T.to_organization_id == org_id))
                 .order_by(T.proposed_at.desc()).all())
    return LineageOut(batch_id=str(batch_id), made_by=made_by, used_in=used_in,
                      transfers=[_transfer_out(db, x, org_id) for x in transfers])


# --- Custody transfers ----------------------------------------------------------------


@router.post("/batches/{batch_id}/transfer", response_model=TransferOut, status_code=status.HTTP_201_CREATED)
def propose_transfer(batch_id: str, payload: TransferIn, user: models.User = Depends(require("supply_chain.write")),
                     db: Session = Depends(get_db)):
    """Offer a whole batch to a company you supply. They see the plots and
    producers behind it once they accept: they need them for their own due
    diligence."""
    _lock(db, [batch_id])
    b = _usable(db, batch_id, user)
    org_id = str(user.organization_id)
    rel = (db.query(REL).filter(REL.status == "active", REL.supplier_organization_id == org_id,
                                REL.buyer_organization_id == payload.to_organization_id.strip()).first())
    if rel is None:
        raise HTTPException(status_code=404, detail="That company isn't connected to you as a buyer")
    if not b.inputs:
        raise HTTPException(status_code=422, detail="This batch has no collections behind it, so it can't be traced. Link its collections first.")
    x = T(batch_id=str(b.id), from_organization_id=org_id, to_organization_id=str(rel.buyer_organization_id),
          relationship_id=str(rel.id), sent_kg=_r(b.output_kg), status="proposed",
          note=(payload.note or "").strip() or None, proposed_by_name=user.name)
    b.status = "in_transfer"
    db.add(x)
    db.flush()
    me = db.get(models.Organization, org_id)
    to = db.get(models.Organization, rel.buyer_organization_id)
    label = b.label or "a batch"
    _record_both(db, x, "custody.proposed", {
        org_id: f"Offered {label} ({float(x.sent_kg):g} kg) to {to.name}",
        str(to.id): f"{me.name} is handing you {label} ({float(x.sent_kg):g} kg); weigh it and accept",
    }, user)
    db.commit()
    return _transfer_out(db, x, org_id)


@router.get("/transfers", response_model=list[TransferOut])
def list_transfers(direction: str | None = None, state: str | None = None,
                   user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    org_id = str(user.organization_id)
    if direction == "incoming":
        q = db.query(T).filter(T.to_organization_id == org_id)
    elif direction == "outgoing":
        q = db.query(T).filter(T.from_organization_id == org_id)
    else:
        q = db.query(T).filter(or_(T.to_organization_id == org_id, T.from_organization_id == org_id))
    if state:
        q = q.filter(T.status == state)
    return [_transfer_out(db, x, org_id) for x in q.order_by(T.proposed_at.desc()).all()]


def _transfer(db: Session, transfer_id: str, org_id: str, side: str) -> T:
    try:
        x = db.query(T).filter(T.id == transfer_id).with_for_update().first()
    except Exception:
        db.rollback()
        x = None
    owner = str(x.to_organization_id if side == "to" else x.from_organization_id) if x else None
    if x is None or owner != org_id:
        raise HTTPException(status_code=404, detail="Transfer not found")
    if x.status != "proposed":
        raise HTTPException(status_code=409, detail="This transfer has already been answered or cancelled")
    return x


@router.post("/transfers/{transfer_id}/accept", response_model=TransferOut)
def accept_transfer(transfer_id: str, payload: AcceptIn, user: models.User = Depends(require("supply_chain.write")),
                    db: Session = Depends(get_db)):
    """Receive the batch at the weight you measured. More than was sent is
    refused; a shortfall is recorded as transit loss."""
    org_id = str(user.organization_id)
    x = _transfer(db, transfer_id, org_id, "to")
    received = _r(payload.received_kg)
    if received > float(x.sent_kg) + EPS:
        raise HTTPException(status_code=422, detail=(
            f"You can't receive more than was sent ({float(x.sent_kg):g} kg). Re-weigh, or ask the sender to correct the batch."))
    rel = db.get(REL, x.relationship_id)
    if rel is None or rel.status != "active":
        raise HTTPException(status_code=409, detail="Your companies are no longer connected; this transfer can't be accepted")
    b = db.get(models.Batch, x.batch_id)
    b.organization_id = org_id
    b.status = "open"
    received_batch = b
    if received < float(x.sent_kg) - EPS:
        _, made = transform(db, org_id, user, "transit_loss", [b], [OutputIn(output_kg=received, label=b.label)],
                            _r(float(x.sent_kg) - received), f"Weighed on receipt: {received:g} of {float(x.sent_kg):g} kg",
                            origin="transfer")
        received_batch = made[0]
    x.status = "accepted"
    x.received_kg = received
    x.received_batch_id = str(received_batch.id)
    x.responded_by_name = user.name
    x.responded_at = _now()
    x.response_note = (payload.note or "").strip() or None
    me = db.get(models.Organization, org_id)
    sender = db.get(models.Organization, x.from_organization_id)
    label = b.label or "the batch"
    short = f"; {float(x.sent_kg) - received:g} kg short" if received < float(x.sent_kg) - EPS else ""
    _record_both(db, x, "custody.accepted", {
        str(sender.id): f"{me.name} received {label} at {received:g} kg{short}",
        org_id: f"Received {label} from {sender.name} at {received:g} kg{short}",
    }, user)
    db.commit()
    return _transfer_out(db, x, org_id)


@router.post("/transfers/{transfer_id}/reject", response_model=TransferOut)
def reject_transfer(transfer_id: str, payload: RejectIn, user: models.User = Depends(require("supply_chain.write")),
                    db: Session = Depends(get_db)):
    org_id = str(user.organization_id)
    x = _transfer(db, transfer_id, org_id, "to")
    db.get(models.Batch, x.batch_id).status = "open"
    x.status = "rejected"
    x.responded_by_name = user.name
    x.responded_at = _now()
    x.response_note = payload.note.strip()
    me = db.get(models.Organization, org_id)
    _record_both(db, x, "custody.rejected", {
        str(x.from_organization_id): f"{me.name} refused the batch: {x.response_note}",
        org_id: f"Refused a batch: {x.response_note}",
    }, user)
    db.commit()
    return _transfer_out(db, x, org_id)


@router.post("/transfers/{transfer_id}/cancel", response_model=TransferOut)
def cancel_transfer(transfer_id: str, user: models.User = Depends(require("supply_chain.write")),
                    db: Session = Depends(get_db)):
    org_id = str(user.organization_id)
    x = _transfer(db, transfer_id, org_id, "from")
    db.get(models.Batch, x.batch_id).status = "open"
    x.status = "cancelled"
    x.responded_by_name = user.name
    x.responded_at = _now()
    me = db.get(models.Organization, org_id)
    _record_both(db, x, "custody.cancelled", {
        org_id: "Cancelled a batch handover",
        str(x.to_organization_id): f"{me.name} cancelled the batch handover",
    }, user)
    db.commit()
    return _transfer_out(db, x, org_id)
