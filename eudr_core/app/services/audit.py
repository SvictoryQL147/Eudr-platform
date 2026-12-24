"""
Append-only audit log.

Every create / change / delete of a tracked record is written to
`audit_events` automatically by a SQLAlchemy `before_flush` hook, in the
same transaction as the change itself — so there is no way to change data
through the API without leaving a trace, and no audit row without the
change. The actor comes from `session.info["actor"]`, set by
`get_current_user`. The database trigger in migration 0002 refuses UPDATE
and DELETE on the table.

Sign-ins, password changes and invitations aren't row changes, so routes
call `record()` for those directly.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import event, inspect
from sqlalchemy.orm import Session

from app.models import core as m

_SKIP_FIELDS = {"client_ref", "geometry", "password_hash", "session_version", "created_at", "uploaded_at", "last_login_at",
                "extracted_fields", "extraction_confidence", "computed_at", "updated_at",
                "done_count", "status_detail", "evidence_pack", "geojson", "track", "checks", "token_hash",
                "view_count", "last_viewed_at"}


# Personal data the log records as changed, but only by its last 4 characters.
_MASKED_FIELDS = {"national_id_number", "phone_number"}


def _mask(v):
    return None if v is None else "\u2022\u2022\u2022\u2022" + str(v)[-4:]


def _label(obj) -> tuple[str, str]:
    """(entity_type, human description) for a tracked object."""
    if isinstance(obj, m.Farmer):
        return "farmer", f"farmer {obj.full_name}"
    if isinstance(obj, m.Farm):
        return "farm", f"farm {obj.name or str(obj.id)[:8]}"
    if isinstance(obj, m.Harvest):
        return "harvest", f"harvest of {obj.quantity_kg:,.0f} kg"
    if isinstance(obj, m.CollectionEvent):
        return "collection", f"collection of {obj.weight_kg:,.0f} kg"
    if isinstance(obj, m.Batch):
        return "batch", f"batch of {obj.output_kg:,.0f} kg"
    if isinstance(obj, m.Shipment):
        return "shipment", f"shipment {obj.reference or str(obj.id)[:8]}"
    if isinstance(obj, m.Document):
        dt = obj.document_type.value if hasattr(obj.document_type, "value") else obj.document_type
        return "document", f"document {obj.original_filename or str(dt).replace('_', ' ')}"
    if isinstance(obj, m.ComplianceAssessment):
        return "shipment", f"readiness check (score {obj.readiness_score}{', blocked' if obj.is_blocked else ''})"
    if isinstance(obj, m.ScreeningJob):
        return "screening", f"deforestation screening of {obj.farm_count} farm(s)"
    if isinstance(obj, m.User):
        return "user", f"team member {obj.name} ({obj.email})"
    if isinstance(obj, m.Organization):
        return "organization", f"organization {obj.name}"
    if isinstance(obj, m.BoundaryWalk):
        return "farm", f"boundary walk ({obj.verdict.replace('_', ' ')}, {obj.overlap_ratio:.0%} overlap)"
    if isinstance(obj, m.ShipmentDeclaration):
        return "shipment", f"declaration v{obj.version} for the EU due diligence statement"
    if isinstance(obj, m.ShipmentRiskAssessment):
        return "shipment", f"risk assessment v{obj.version} (conclusion: {obj.conclusion.replace('_', ' ')})"
    if isinstance(obj, m.ShipmentShare):
        return "shipment", f"buyer link for {obj.recipient_name}"
    if isinstance(obj, m.FindingWaiver):
        return "shipment", f"waiver of {obj.rule_id} on {str(obj.entity_id)[:8]} (reason: {obj.reason})"
    if isinstance(obj, m.ShipmentBatch):
        return "shipment", f"link of batch {str(obj.batch_id)[:8]} to this shipment"
    if isinstance(obj, m.DdsStatement):
        return "dds_statement", f"due diligence statement {obj.reference_number} ({float(obj.declared_quantity_kg):,.0f} kg)"
    if isinstance(obj, m.DdsAllocation):
        return "dds_statement", f"allocation of {float(obj.quantity_kg):,.0f} kg from shipment {str(obj.shipment_id)[:8]}"
    if isinstance(obj, m.BatchInput):
        return "batch", f"input of {obj.quantity_kg:,.0f} kg from collection {str(obj.collection_event_id)[:8]}"
    return obj.__class__.__name__.lower(), obj.__class__.__name__


_TRACKED = (m.Farmer, m.Farm, m.Harvest, m.CollectionEvent, m.Batch, m.Shipment, m.Document,
            m.ComplianceAssessment, m.ScreeningJob, m.User, m.Organization,
            # The links that make up the traceability chain: a batch added to or
            # removed from a shipment, and which collections went into a batch.
            m.ShipmentBatch, m.BatchInput,
            # Compliance decisions
            m.ShipmentDeclaration, m.FindingWaiver, m.ShipmentRiskAssessment, m.ShipmentShare,
            # WalkProof boundary walks (logged on the farm)
            m.BoundaryWalk,
            # Due diligence statements and the shipments counted against them
            m.DdsStatement, m.DdsAllocation)


def _jsonable(v):
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    if isinstance(v, Decimal):
        return float(v)
    if hasattr(v, "value"):
        return v.value
    if isinstance(v, (str, int, float, bool)) or v is None:
        return v
    return str(v)


def _changes(obj) -> dict:
    out = {}
    state = inspect(obj)
    for attr in state.mapper.column_attrs:
        if attr.key in _SKIP_FIELDS:
            continue
        hist = state.attrs[attr.key].history
        if hist.has_changes():
            old = hist.deleted[0] if hist.deleted else None
            new = hist.added[0] if hist.added else None
            if old != new:
                if attr.key in _MASKED_FIELDS:
                    old, new = _mask(old), _mask(new)
                out[attr.key] = {"from": _jsonable(old), "to": _jsonable(new)}
    return out


def _org_id(obj, actor):
    org = getattr(obj, "organization_id", None)
    if org is None and isinstance(obj, m.Organization):
        org = obj.id
    if org is None and actor is not None:
        org = actor.organization_id
    return str(org) if org else None


def _entity_id(obj) -> str:
    """Links are logged on the record they belong to, so a shipment's or a
    batch's history shows them."""
    if isinstance(obj, (m.ComplianceAssessment, m.ShipmentBatch, m.ShipmentDeclaration, m.FindingWaiver,
                        m.ShipmentRiskAssessment, m.ShipmentShare)):
        return str(obj.shipment_id)
    if isinstance(obj, m.BatchInput):
        return str(obj.batch_id)
    if isinstance(obj, m.DdsAllocation):
        return str(obj.dds_statement_id)
    if isinstance(obj, m.BoundaryWalk):
        return str(obj.farm_id)
    return str(obj.id)


def _event(session: Session, action: str, obj=None, summary: str = "", changes: dict | None = None,
           entity_type: str | None = None, entity_id: str | None = None, actor=None):
    actor = actor if actor is not None else session.info.get("actor")
    return m.AuditEvent(
        id=m._uuid(),
        organization_id=_org_id(obj, actor) if obj is not None else (str(actor.organization_id) if actor else None),
        user_id=str(actor.id) if actor else None,
        # Someone outside the organisation (a buyer using a share link) has no
        # user account; the route names them in session.info["actor_label"].
        user_name=actor.name if actor else (session.info.get("actor_label") or "System"),
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        summary=summary,
        changes=changes or None,
        ip=session.info.get("ip"),
    )


def record(session: Session, action: str, summary: str, *, actor=None, entity_type=None, entity_id=None,
           organization_id=None, changes=None):
    """Explicit event (sign-in, password change, invitation...)."""
    ev = _event(session, action, None, summary, changes, entity_type, entity_id, actor=actor)
    if organization_id:
        ev.organization_id = str(organization_id)
    session.add(ev)
    return ev


@event.listens_for(Session, "before_flush")
def _audit_before_flush(session: Session, flush_context, instances):
    if session.info.get("audit_disabled"):
        return
    events = []
    # Rows created earlier in this same transaction: a follow-up tweak (OCR
    # fields, computed totals) is part of "created", not a separate edit.
    created = session.info.setdefault("audit_created", set())
    for obj in list(session.new):
        if isinstance(obj, _TRACKED):
            if getattr(obj, "id", None) is None:
                obj.id = m._uuid()
            created.add(str(obj.id))
            et, desc = _label(obj)
            action = "assessment.run" if isinstance(obj, m.ComplianceAssessment) else (
                "screening.start" if isinstance(obj, m.ScreeningJob) else (
                    "shipment.batch_added" if isinstance(obj, m.ShipmentBatch) else (
                        "batch.input_added" if isinstance(obj, m.BatchInput) else (
                            "shipment.declared" if isinstance(obj, m.ShipmentDeclaration) else (
                                "finding.waived" if isinstance(obj, m.FindingWaiver) else (
                                    "shipment.risk_assessed" if isinstance(obj, m.ShipmentRiskAssessment) else (
                                        "shipment.shared" if isinstance(obj, m.ShipmentShare) else (
                                            "farm.boundary_walked" if isinstance(obj, m.BoundaryWalk) else f"{et}.create"))))))))
            verb = {"assessment.run": "Ran", "screening.start": "Started",
                    "shipment.batch_added": "Added", "batch.input_added": "Recorded",
                    "shipment.declared": "Made", "finding.waived": "Granted", "farm.boundary_walked": "Checked",
                    "shipment.risk_assessed": "Signed", "shipment.shared": "Created"}.get(action, "Created")
            eid = _entity_id(obj)
            events.append(_event(session, action, obj, f"{verb} {desc}", None, et, eid))
    for obj in list(session.dirty):
        if (isinstance(obj, _TRACKED) and not isinstance(obj, m.ScreeningJob) and str(obj.id) not in created
                and session.is_modified(obj)):
            changes = _changes(obj)
            if not changes:
                continue
            et, desc = _label(obj)
            if isinstance(obj, m.User) and "is_active" in changes:
                verb = "Reactivated" if changes["is_active"]["to"] else "Deactivated"
                action = "user.reactivate" if changes["is_active"]["to"] else "user.deactivate"
            elif isinstance(obj, m.ShipmentDeclaration) and "withdrawn_at" in changes:
                verb, action = "Withdrew", "shipment.declaration_withdrawn"
            elif isinstance(obj, m.ShipmentDeclaration):
                verb, action = "Updated", "shipment.declaration_updated"
            elif isinstance(obj, m.ShipmentShare) and "revoked_at" in changes:
                verb, action = "Revoked", "shipment.share_revoked"
            elif isinstance(obj, m.ShipmentShare) and "buyer_dds_reference" in changes:
                verb, action = "Received the DDS reference via", "shipment.buyer_reference_received"
            elif isinstance(obj, m.ShipmentShare):
                continue  # view counts aren't worth an audit line
            elif isinstance(obj, m.DdsStatement) and "withdrawn_at" in changes:
                verb, action = "Withdrew", "dds_statement.withdrawn"
            elif isinstance(obj, m.DdsAllocation) and "released_at" in changes:
                verb, action = "Released", "dds_statement.allocation_released"
            elif isinstance(obj, m.FindingWaiver) and "revoked_at" in changes:
                verb, action = "Revoked", "finding.waiver_revoked"
            else:
                verb, action = "Updated", f"{et}.update"
            fields = ", ".join(k.replace("_", " ") for k in changes)
            events.append(_event(session, action, obj, f"{verb} {desc} ({fields})", changes, et, _entity_id(obj)))
    for obj in list(session.deleted):
        if isinstance(obj, _TRACKED):
            et, desc = _label(obj)
            action = "shipment.batch_removed" if isinstance(obj, m.ShipmentBatch) else f"{et}.delete"
            verb = "Removed" if isinstance(obj, m.ShipmentBatch) else "Deleted"
            events.append(_event(session, action, obj, f"{verb} {desc}", None, et, _entity_id(obj)))
    for ev in events:
        session.add(ev)


@event.listens_for(Session, "after_commit")
@event.listens_for(Session, "after_rollback")
def _audit_reset(session: Session):
    session.info.pop("audit_created", None)
