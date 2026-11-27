from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.encoders import jsonable_encoder
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import get_current_user, get_owned
from app.config import Settings, get_settings
from app.database import get_db
from app.models import core as models
from app.permissions import require, writes_require
from app.schemas.core import (
    AssessmentSummary,
    DeclarationOut,
    DeclarationUpdate,
    DeclarationWithdraw,
    FindingOut,
    ReadinessOut,
    RiskAssessmentCreate,
    RiskAssessmentOut,
    WaiverCreate,
    WaiverOut,
)
from app.services.compliance_engine import build_context_from_db, run_all_rules
from app.services import risk_assessment
from app.services.eu_geojson import check_feature_collection, to_eu_upload
from app.services.evidence_pack import build_evidence_pack, build_geojson
from app.services.readiness import compute_readiness

router = APIRouter(prefix="/api/v1/shipments", tags=["compliance"], dependencies=[writes_require("compliance.run")])

# EUDR's core requirements: no waiver can make these go away. A plot must be
# mapped, and screened as low risk with real (not demo) satellite data.
NOT_WAIVABLE = {"farm.missing_geolocation", "farm.deforestation_risk", "farm.deforestation_demo_result"}


def live_declaration(db: Session, shipment_id: str) -> models.ShipmentDeclaration | None:
    return (
        db.query(models.ShipmentDeclaration)
        .filter(models.ShipmentDeclaration.shipment_id == shipment_id, models.ShipmentDeclaration.withdrawn_at.is_(None))
        .first()
    )


def ensure_not_declared(db: Session, shipment_id: str) -> None:
    if live_declaration(db, shipment_id) is not None:
        raise HTTPException(
            status_code=409,
            detail="This shipment has been declared and is locked. An admin can withdraw the declaration to amend it.",
        )


def _active_waivers(db: Session, shipment_id: str) -> dict[tuple[str, str], models.FindingWaiver]:
    rows = (
        db.query(models.FindingWaiver)
        .filter(models.FindingWaiver.shipment_id == shipment_id, models.FindingWaiver.revoked_at.is_(None))
        .all()
    )
    return {(w.rule_id, str(w.entity_id)): w for w in rows}


def _finding_out(f, waiver: models.FindingWaiver | None, severity: str) -> FindingOut:
    return FindingOut(
        rule_id=f.rule_id,
        severity=severity,
        title=f.title,
        message=f.message,
        remediation=f.remediation,
        entity_type=f.entity_type,
        entity_id=str(f.entity_id),
        status="waived" if waiver else "open",
        waivable=f.rule_id not in NOT_WAIVABLE,
        waiver_id=str(waiver.id) if waiver else None,
        waiver_reason=waiver.reason if waiver else None,
        waived_by=waiver.waived_by_name if waiver else None,
    )


def run_assessment(shipment_id: str, db: Session, settings: Settings):
    """Runs every rule, applies active waivers, saves the result. Waived
    findings are kept (marked waived, with the reason) but don't count
    towards the score or the block."""
    try:
        ctx = build_context_from_db(shipment_id, db)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    findings = run_all_rules(ctx, settings)
    waivers = _active_waivers(db, shipment_id)
    matched = {id(f): waivers.get((f.rule_id, str(f.entity_id))) for f in findings}
    for f in findings:  # a waiver never applies to a non-waivable rule
        if f.rule_id in NOT_WAIVABLE:
            matched[id(f)] = None
    counted = [f for f in findings if matched[id(f)] is None]
    result = compute_readiness(counted, settings)

    assessment = models.ComplianceAssessment(
        shipment_id=shipment_id, readiness_score=result.score, is_blocked=result.is_blocked
    )
    db.add(assessment)
    db.flush()
    for f in findings:
        w = matched[id(f)]
        db.add(
            models.ComplianceFinding(
                assessment_id=assessment.id,
                rule_id=f.rule_id,
                severity=models.FindingSeverity(f.severity),
                title=f.title,
                message=f.message,
                remediation=f.remediation,
                entity_type=f.entity_type,
                entity_id=f.entity_id,
                status=models.FindingStatus.WAIVED if w else models.FindingStatus.OPEN,
                reviewer_user_id=w.waived_by_user_id if w else None,
                resolution_note=w.reason if w else None,
            )
        )
    db.flush()
    out = ReadinessOut(
        shipment_id=shipment_id,
        score=result.score,
        is_blocked=result.is_blocked,
        computed_at=assessment.computed_at or datetime.now(timezone.utc),
        findings=[_finding_out(f, matched[id(f)], f.severity) for f in findings],
    )
    return assessment, out


@router.post("/{shipment_id}/assess", response_model=ReadinessOut, status_code=status.HTTP_201_CREATED)
def assess_shipment(
    shipment_id: str,
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    """Runs every rule against the current state of the shipment's
    traceability graph and saves the result. Assessments are kept, not
    updated in place, so the history of a shipment's readiness is preserved."""
    get_owned(db, models.Shipment, shipment_id, user, "Shipment")
    assessment, out = run_assessment(shipment_id, db, settings)
    db.commit()
    db.refresh(assessment)
    out.computed_at = assessment.computed_at
    return out


@router.get("/{shipment_id}/readiness", response_model=ReadinessOut)
def get_readiness(shipment_id: str, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Returns the most recent assessment. Does NOT re-run the rules —
    call POST .../assess for a fresh score."""
    get_owned(db, models.Shipment, shipment_id, user, "Shipment")
    assessment = (
        db.query(models.ComplianceAssessment)
        .filter(models.ComplianceAssessment.shipment_id == shipment_id)
        .order_by(models.ComplianceAssessment.computed_at.desc())
        .first()
    )
    if assessment is None:
        raise HTTPException(
            status_code=404,
            detail=f"No assessment found for shipment {shipment_id} — POST .../assess first",
        )
    waivers = _active_waivers(db, shipment_id)
    findings = []
    for f in assessment.findings:
        waiver = waivers.get((f.rule_id, str(f.entity_id))) if f.status == models.FindingStatus.WAIVED else None
        out = _finding_out(f, waiver, f.severity.value)
        if f.status == models.FindingStatus.WAIVED and waiver is None:
            # waived at the time; the waiver was revoked since
            out.status, out.waiver_reason = "waived", f.resolution_note
        findings.append(out)
    return ReadinessOut(
        shipment_id=shipment_id,
        score=assessment.readiness_score,
        is_blocked=assessment.is_blocked,
        computed_at=assessment.computed_at,
        findings=findings,
    )


@router.get("/{shipment_id}/assessments", response_model=list[AssessmentSummary])
def assessment_history(shipment_id: str, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Every past assessment, newest first — shows how readiness moved as
    gaps were fixed."""
    get_owned(db, models.Shipment, shipment_id, user, "Shipment")
    rows = (
        db.query(models.ComplianceAssessment)
        .filter(models.ComplianceAssessment.shipment_id == shipment_id)
        .order_by(models.ComplianceAssessment.computed_at.desc())
        .all()
    )
    return [
        AssessmentSummary(
            id=str(a.id),
            score=a.readiness_score,
            is_blocked=a.is_blocked,
            computed_at=a.computed_at,
            finding_count=len(a.findings),
        )
        for a in rows
    ]


# --- Waivers --------------------------------------------------------------


@router.get("/{shipment_id}/waivers", response_model=list[WaiverOut])
def list_waivers(shipment_id: str, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Every waiver on this shipment, revoked ones included, newest first."""
    get_owned(db, models.Shipment, shipment_id, user, "Shipment")
    return (
        db.query(models.FindingWaiver)
        .filter(models.FindingWaiver.shipment_id == shipment_id)
        .order_by(models.FindingWaiver.created_at.desc())
        .all()
    )


@router.post("/{shipment_id}/waivers", response_model=WaiverOut, status_code=status.HTTP_201_CREATED)
def create_waiver(
    shipment_id: str,
    payload: WaiverCreate,
    user: models.User = Depends(require("compliance.review")),
    db: Session = Depends(get_db),
):
    """Waive one finding on this shipment, with a written reason. Only
    compliance reviewers and admins can. Re-run the check to see the effect."""
    shipment = get_owned(db, models.Shipment, shipment_id, user, "Shipment")
    ensure_not_declared(db, shipment_id)
    if payload.rule_id in NOT_WAIVABLE:
        raise HTTPException(status_code=422, detail="This check is an EUDR requirement and can't be waived. Fix the data instead.")
    latest = (
        db.query(models.ComplianceAssessment)
        .filter(models.ComplianceAssessment.shipment_id == shipment_id)
        .order_by(models.ComplianceAssessment.computed_at.desc())
        .first()
    )
    if latest is None or not any(
        f.rule_id == payload.rule_id and str(f.entity_id) == payload.entity_id for f in latest.findings
    ):
        raise HTTPException(status_code=422, detail="That finding isn't in this shipment's latest check. Re-run the check first.")
    waiver = models.FindingWaiver(
        organization_id=shipment.organization_id,
        shipment_id=shipment_id,
        rule_id=payload.rule_id,
        entity_id=payload.entity_id,
        reason=payload.reason.strip(),
        waived_by_user_id=str(user.id),
        waived_by_name=user.name,
    )
    db.add(waiver)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="This finding is already waived")
    db.refresh(waiver)
    return waiver


@router.post("/{shipment_id}/waivers/{waiver_id}/revoke", response_model=WaiverOut)
def revoke_waiver(
    shipment_id: str,
    waiver_id: str,
    user: models.User = Depends(require("compliance.review")),
    db: Session = Depends(get_db),
):
    get_owned(db, models.Shipment, shipment_id, user, "Shipment")
    ensure_not_declared(db, shipment_id)
    waiver = db.get(models.FindingWaiver, waiver_id)
    if waiver is None or str(waiver.shipment_id) != str(shipment_id):
        raise HTTPException(status_code=404, detail="Waiver not found")
    if waiver.revoked_at is None:
        waiver.revoked_at = datetime.now(timezone.utc)
        waiver.revoked_by_name = user.name
        db.commit()
        db.refresh(waiver)
    return waiver


# --- Declarations ---------------------------------------------------------


@router.get("/{shipment_id}/declarations", response_model=list[DeclarationOut])
def list_declarations(shipment_id: str, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Every declaration of this shipment, withdrawn ones included, newest first."""
    get_owned(db, models.Shipment, shipment_id, user, "Shipment")
    return (
        db.query(models.ShipmentDeclaration)
        .filter(models.ShipmentDeclaration.shipment_id == shipment_id)
        .order_by(models.ShipmentDeclaration.version.desc())
        .all()
    )


@router.post("/{shipment_id}/declare", response_model=DeclarationOut, status_code=status.HTTP_201_CREATED)
def declare_shipment(
    shipment_id: str,
    user: models.User = Depends(require("compliance.review")),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    """Declare the shipment for its EU due diligence statement.

    Runs a fresh check (it must not be blocked), then freezes a copy of the
    evidence pack and plot GeoJSON and locks the shipment against edits."""
    shipment = get_owned(db, models.Shipment, shipment_id, user, "Shipment")
    ensure_not_declared(db, shipment_id)
    if not shipment.batch_links:
        raise HTTPException(status_code=422, detail="Add at least one batch before declaring this shipment")
    risk = latest_risk_assessment(db, shipment_id)
    if risk is None or risk.conclusion != "negligible":
        raise HTTPException(
            status_code=422,
            detail="Record a risk assessment that concludes the risk is negligible before declaring (EUDR Articles 10 and 11).",
        )
    geo_report = check_feature_collection(to_eu_upload(build_geojson(shipment, db)))
    if not geo_report.ok:
        raise HTTPException(
            status_code=422,
            detail="The plot GeoJSON would be rejected by the EU Information System: "
            + "; ".join(e.message for e in geo_report.errors[:3]),
        )
    assessment, out = run_assessment(shipment_id, db, settings)
    if out.is_blocked:
        db.commit()  # keep the check that blocked it in the history
        raise HTTPException(
            status_code=422,
            detail="This shipment has open critical findings. Fix them (or waive them with a reason, where allowed) before declaring.",
        )
    db.flush()
    db.refresh(shipment)
    pack = build_evidence_pack(shipment, db)
    pack["waivers"] = [
        {"rule_id": w.rule_id, "entity_id": w.entity_id, "reason": w.reason, "waived_by": w.waived_by_name,
         "waived_at": w.created_at}
        for w in _active_waivers(db, shipment_id).values()
    ]
    pack["risk_assessment"] = _risk_dict(risk)
    version = (
        db.query(models.ShipmentDeclaration)
        .filter(models.ShipmentDeclaration.shipment_id == shipment_id)
        .count()
    ) + 1
    declaration = models.ShipmentDeclaration(
        organization_id=shipment.organization_id,
        shipment_id=shipment_id,
        version=version,
        declared_by_user_id=str(user.id),
        declared_by_name=user.name,
        assessment_id=str(assessment.id),
        readiness_score=out.score,
        evidence_pack=jsonable_encoder(pack),
        geojson=jsonable_encoder(build_geojson(shipment, db)),
    )
    db.add(declaration)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="This shipment was just declared by someone else")
    db.refresh(declaration)
    return declaration


@router.patch("/{shipment_id}/declaration", response_model=DeclarationOut)
def update_declaration(
    shipment_id: str,
    payload: DeclarationUpdate,
    user: models.User = Depends(require("compliance.review")),
    db: Session = Depends(get_db),
):
    """Record the reference and verification numbers TRACES gave the DDS.
    These are the only things that can change on a declaration."""
    get_owned(db, models.Shipment, shipment_id, user, "Shipment")
    declaration = live_declaration(db, shipment_id)
    if declaration is None:
        raise HTTPException(status_code=404, detail="This shipment hasn't been declared")
    if payload.dds_reference is not None:
        declaration.dds_reference = payload.dds_reference.strip() or None
    if payload.dds_verification_number is not None:
        declaration.dds_verification_number = payload.dds_verification_number.strip() or None
    db.commit()
    db.refresh(declaration)
    return declaration


@router.post("/{shipment_id}/declaration/withdraw", response_model=DeclarationOut)
def withdraw_declaration(
    shipment_id: str,
    payload: DeclarationWithdraw,
    user: models.User = Depends(require("compliance.withdraw")),
    db: Session = Depends(get_db),
):
    """Withdraw the declaration so the shipment can be amended (admins only).
    The declaration and its frozen copy are kept; declaring again makes a
    new version."""
    get_owned(db, models.Shipment, shipment_id, user, "Shipment")
    declaration = live_declaration(db, shipment_id)
    if declaration is None:
        raise HTTPException(status_code=404, detail="This shipment hasn't been declared")
    declaration.withdrawn_at = datetime.now(timezone.utc)
    declaration.withdrawn_by_name = user.name
    declaration.withdrawn_reason = payload.reason.strip()
    db.commit()
    db.refresh(declaration)
    return declaration


# --- Risk assessment (EUDR Art. 10 and 11) ----------------------------------


def latest_risk_assessment(db: Session, shipment_id: str) -> models.ShipmentRiskAssessment | None:
    return (
        db.query(models.ShipmentRiskAssessment)
        .filter(models.ShipmentRiskAssessment.shipment_id == shipment_id)
        .order_by(models.ShipmentRiskAssessment.version.desc())
        .first()
    )


def _risk_dict(r: models.ShipmentRiskAssessment) -> dict:
    titles = {c[0]: c[1] for c in risk_assessment.CRITERIA}
    return {
        "version": r.version,
        "country_risk": r.country_risk,
        "risks": [{**x, "title": titles.get(x.get("criterion"), x.get("criterion"))} for x in r.risks],
        "mitigation": r.mitigation,
        "conclusion": r.conclusion,
        "summary": r.summary,
        "assessed_by": r.assessed_by_name,
        "assessed_at": r.created_at,
    }


@router.get("/{shipment_id}/risk-assessment/draft")
def risk_assessment_draft(shipment_id: str, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The Article 10 criteria, each pre-filled with a suggested level and
    the evidence Ala Trace already has. A starting point: the reviewer sets
    every level and signs."""
    shipment = get_owned(db, models.Shipment, shipment_id, user, "Shipment")
    return risk_assessment.build_draft(shipment, db)


@router.get("/{shipment_id}/risk-assessments", response_model=list[RiskAssessmentOut])
def list_risk_assessments(shipment_id: str, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Every saved version, newest first. The newest one counts."""
    get_owned(db, models.Shipment, shipment_id, user, "Shipment")
    return (
        db.query(models.ShipmentRiskAssessment)
        .filter(models.ShipmentRiskAssessment.shipment_id == shipment_id)
        .order_by(models.ShipmentRiskAssessment.version.desc())
        .all()
    )


@router.post("/{shipment_id}/risk-assessments", response_model=RiskAssessmentOut, status_code=status.HTTP_201_CREATED)
def create_risk_assessment(
    shipment_id: str,
    payload: RiskAssessmentCreate,
    user: models.User = Depends(require("compliance.review")),
    db: Session = Depends(get_db),
):
    """Sign a risk assessment for this shipment. Saving again makes a new
    version; versions are never edited."""
    shipment = get_owned(db, models.Shipment, shipment_id, user, "Shipment")
    ensure_not_declared(db, shipment_id)
    problem = risk_assessment.validate(payload)
    if problem:
        raise HTTPException(status_code=422, detail=problem)
    latest = latest_risk_assessment(db, shipment_id)
    row = models.ShipmentRiskAssessment(
        organization_id=shipment.organization_id,
        shipment_id=shipment_id,
        version=(latest.version if latest else 0) + 1,
        country_risk=payload.country_risk,
        risks=[r.model_dump() for r in payload.risks],
        mitigation=[m.model_dump() for m in payload.mitigation],
        conclusion=payload.conclusion,
        summary=payload.summary.strip(),
        assessed_by_user_id=str(user.id),
        assessed_by_name=user.name,
    )
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Someone saved a risk assessment at the same moment. Reload and try again.")
    db.refresh(row)
    return row
