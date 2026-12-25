"""Company profile, and links between suppliers and buyers.

An admin invites another company by email and says which side it will be
on (buyer or supplier). Someone with an account accepts on behalf of the
organisation they are acting for. Either side can end an active link; the
row stays, so the history of who worked with whom is kept.

A link shares nothing by itself: each side sees only the other's name,
type, country and verification status. What a buyer may see of a
supplier's records is granted separately.
"""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.config import Settings, get_settings
from app.database import get_db
from app.models import core as models
from app.permissions import require
from app.schemas.organizations import (
    IncomingInvitationOut,
    OrganizationProfileOut,
    OrganizationProfileUpdate,
    PartnerOut,
    RelationshipAccept,
    RelationshipEnd,
    RelationshipInvite,
    RelationshipInviteResult,
    RelationshipOut,
)
from app.services import audit, email

router = APIRouter(prefix="/api/v1", tags=["organizations"])
REL = models.OrganizationRelationship
INVITE_TTL = timedelta(days=14)


def _hash(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _profile(org: models.Organization) -> OrganizationProfileOut:
    out = OrganizationProfileOut.model_validate(org)
    out.organization_type_label = models.ORGANIZATION_TYPES.get(org.organization_type, org.organization_type)
    return out


def _partner(org: models.Organization | None) -> PartnerOut | None:
    if org is None:
        return None
    return PartnerOut(id=str(org.id), name=org.name, organization_type=org.organization_type,
                      organization_type_label=models.ORGANIZATION_TYPES.get(org.organization_type, org.organization_type),
                      country_code=org.country_code, verification_status=org.verification_status)


def _my_side(rel: REL, org_id: str) -> str:
    if str(rel.supplier_organization_id or "") == org_id:
        return "supplier"
    if str(rel.buyer_organization_id or "") == org_id:
        return "buyer"
    # The inviter of a pending invitation is on the side opposite the invitee.
    return "supplier" if rel.invitee_side == "buyer" else "buyer"


def _out(db: Session, rel: REL, org_id: str) -> RelationshipOut:
    side = _my_side(rel, org_id)
    partner_id = rel.buyer_organization_id if side == "supplier" else rel.supplier_organization_id
    mine = str(rel.inviter_organization_id) == org_id
    return RelationshipOut(
        id=str(rel.id), status=rel.status, my_side=side,
        partner=_partner(db.get(models.Organization, partner_id)) if partner_id else None,
        commodities=list(rel.commodities or []), message=rel.message,
        invite_email=rel.invite_email if mine else None,
        invited_by_name=rel.invited_by_name, invited_by_my_organization=mine,
        created_at=rel.created_at, responded_at=rel.responded_at, responded_by_name=rel.responded_by_name,
        ended_at=rel.ended_at, ended_by_name=rel.ended_by_name, end_reason=rel.end_reason,
    )


def _involving(db: Session, rel_id: str, org_id: str) -> REL:
    """A relationship this organisation is part of (or invited from), else 404."""
    try:
        rel = db.get(REL, rel_id)
    except Exception:
        rel = None
    if rel is None or org_id not in {str(rel.supplier_organization_id or ""), str(rel.buyer_organization_id or ""),
                                     str(rel.inviter_organization_id)}:
        raise HTTPException(status_code=404, detail="Relationship not found")
    return rel


def _record_both(db: Session, rel: REL, action: str, summary_for, actor) -> None:
    """One event in each organisation's own history."""
    for org_id in {str(x) for x in (rel.supplier_organization_id, rel.buyer_organization_id,
                                    rel.inviter_organization_id) if x}:
        audit.record(db, action, summary_for(org_id), actor=actor, entity_type="relationship",
                     entity_id=str(rel.id), organization_id=org_id)


def _other_name(db: Session, rel: REL, org_id: str) -> str:
    side = _my_side(rel, org_id)
    other = rel.buyer_organization_id if side == "supplier" else rel.supplier_organization_id
    org = db.get(models.Organization, other) if other else None
    return org.name if org else rel.invite_email


# --- Company profile ---------------------------------------------------------


@router.get("/organization", response_model=OrganizationProfileOut)
def get_profile(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _profile(db.get(models.Organization, user.organization_id))


@router.patch("/organization", response_model=OrganizationProfileOut)
def update_profile(payload: OrganizationProfileUpdate, user: models.User = Depends(require("organization.manage")),
                   db: Session = Depends(get_db)):
    """Name, type and country. Verification is set by the platform team."""
    org = db.get(models.Organization, user.organization_id)
    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"]:
        org.name = data["name"]
    if data.get("organization_type"):
        org.organization_type = data["organization_type"]
    if "country_code" in data:
        org.country_code = data["country_code"]
    db.commit()
    db.refresh(org)
    return _profile(org)


# --- Relationships -----------------------------------------------------------


@router.get("/relationships", response_model=list[RelationshipOut])
def list_relationships(state: str | None = None, user: models.User = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    """Every link this organisation is part of, and invitations it sent."""
    org_id = str(user.organization_id)
    q = db.query(REL).filter(or_(REL.supplier_organization_id == org_id, REL.buyer_organization_id == org_id,
                                 REL.inviter_organization_id == org_id))
    if state:
        q = q.filter(REL.status == state)
    return [_out(db, r, org_id) for r in q.order_by(REL.created_at.desc()).all()]


@router.get("/relationships/incoming", response_model=list[IncomingInvitationOut])
def incoming(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Open invitations addressed to the signed-in person's email."""
    rows = (db.query(REL).filter(REL.status == "invited", func.lower(REL.invite_email) == user.email.lower())
            .order_by(REL.created_at.desc()).all())
    out = []
    for r in rows:
        if _aware(r.invite_expires_at) and _aware(r.invite_expires_at) < _now():
            continue
        out.append(IncomingInvitationOut(
            id=str(r.id), from_organization=_partner(db.get(models.Organization, r.inviter_organization_id)),
            my_side=r.invitee_side, commodities=list(r.commodities or []), message=r.message,
            invited_by_name=r.invited_by_name, created_at=r.created_at, expires_at=r.invite_expires_at))
    return out


@router.post("/relationships", response_model=RelationshipInviteResult, status_code=status.HTTP_201_CREATED)
def invite(payload: RelationshipInvite, user: models.User = Depends(require("organization.manage")),
           db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    org_id = str(user.organization_id)
    own = (db.query(models.User.id).join(models.OrganizationMembership,
                                         models.OrganizationMembership.user_id == models.User.id)
           .filter(func.lower(models.User.email) == payload.email,
                   models.OrganizationMembership.organization_id == org_id,
                   models.OrganizationMembership.status == "active").first())
    if own is not None:
        raise HTTPException(status_code=422, detail="That person is in your own organisation. Invite someone at the other company.")
    dup = (db.query(REL.id).filter(REL.inviter_organization_id == org_id, REL.status == "invited",
                                   func.lower(REL.invite_email) == payload.email,
                                   REL.invitee_side == payload.their_side).first())
    if dup is not None:
        raise HTTPException(status_code=409, detail="You already sent this person an invitation. Cancel it to send a new one.")
    raw = secrets.token_urlsafe(32)
    rel = REL(
        supplier_organization_id=org_id if payload.their_side == "buyer" else None,
        buyer_organization_id=org_id if payload.their_side == "supplier" else None,
        inviter_organization_id=org_id, invitee_side=payload.their_side, invite_email=payload.email,
        invite_token_hash=_hash(raw), invite_expires_at=_now() + INVITE_TTL,
        commodities=payload.commodities, message=payload.message, status="invited",
        invited_by_user_id=str(user.id), invited_by_name=user.name,
    )
    db.add(rel)
    db.flush()
    audit.record(db, "relationship.invited", f"Invited {payload.email} to connect as a {payload.their_side}",
                 actor=user, entity_type="relationship", entity_id=str(rel.id), organization_id=org_id)
    db.commit()
    db.refresh(rel)
    org = db.get(models.Organization, org_id)
    url = f"{settings.app_url.rstrip('/')}/connections/accept?token={raw}"
    sent = email.send_relationship_invite(settings, payload.email, user.name, org.name, payload.their_side,
                                          payload.commodities, payload.message, url)
    return RelationshipInviteResult(relationship=_out(db, rel, org_id), email_sent=sent, invite_url=None if sent else url)


def _accept(db: Session, rel: REL, user) -> RelationshipOut:
    org_id = str(user.organization_id)
    if rel.status != "invited":
        raise HTTPException(status_code=409, detail="This invitation has already been answered or cancelled")
    if _aware(rel.invite_expires_at) and _aware(rel.invite_expires_at) < _now():
        raise HTTPException(status_code=410, detail="This invitation has expired. Ask them to send a new one.")
    if str(rel.inviter_organization_id) == org_id:
        raise HTTPException(status_code=422, detail="An organisation can't connect with itself. Switch to your company first.")
    if rel.invitee_side == "buyer":
        rel.buyer_organization_id = org_id
    else:
        rel.supplier_organization_id = org_id
    exists = (db.query(REL.id).filter(REL.status == "active",
                                      REL.supplier_organization_id == rel.supplier_organization_id,
                                      REL.buyer_organization_id == rel.buyer_organization_id).first())
    if exists is not None:
        db.rollback()
        raise HTTPException(status_code=409, detail="Your companies are already connected this way")
    rel.status = "active"
    rel.responded_at = _now()
    rel.responded_by_name = user.name
    rel.invite_token_hash = None  # single use
    db.flush()
    _record_both(db, rel, "relationship.accepted",
                 lambda o: f"Connected with {_other_name(db, rel, o)} ({'buyer' if _my_side(rel, o) == 'supplier' else 'supplier'})",
                 user)
    db.commit()
    db.refresh(rel)
    return _out(db, rel, org_id)


def _addressed_to_me(db: Session, rel_id: str, user) -> REL:
    try:
        rel = db.get(REL, rel_id)
    except Exception:
        rel = None
    if rel is None or rel.invite_email.lower() != user.email.lower():
        raise HTTPException(status_code=404, detail="Invitation not found")
    return rel


@router.post("/relationships/accept", response_model=RelationshipOut)
def accept_by_token(payload: RelationshipAccept, user: models.User = Depends(require("organization.manage")),
                    db: Session = Depends(get_db)):
    """Accepts an emailed invitation for the organisation you are acting for.
    The link can be forwarded inside the other company, so it isn't tied to
    the address it was sent to."""
    rel = db.query(REL).filter(REL.invite_token_hash == _hash(payload.token.strip())).with_for_update().first()
    if rel is None:
        raise HTTPException(status_code=404, detail="This invitation link isn't valid. It may have been used or cancelled.")
    return _accept(db, rel, user)


@router.post("/relationships/{rel_id}/accept", response_model=RelationshipOut)
def accept_by_id(rel_id: str, user: models.User = Depends(require("organization.manage")), db: Session = Depends(get_db)):
    return _accept(db, _addressed_to_me(db, rel_id, user), user)


@router.post("/relationships/{rel_id}/decline", status_code=204)
def decline(rel_id: str, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    rel = _addressed_to_me(db, rel_id, user)
    if rel.status != "invited":
        raise HTTPException(status_code=409, detail="This invitation has already been answered or cancelled")
    rel.status = "declined"
    rel.responded_at = _now()
    rel.responded_by_name = user.name
    rel.invite_token_hash = None
    audit.record(db, "relationship.declined", f"{rel.invite_email} declined your invitation to connect",
                 actor=user, entity_type="relationship", entity_id=str(rel.id),
                 organization_id=str(rel.inviter_organization_id))
    db.commit()


@router.post("/relationships/{rel_id}/cancel", response_model=RelationshipOut)
def cancel(rel_id: str, user: models.User = Depends(require("organization.manage")), db: Session = Depends(get_db)):
    org_id = str(user.organization_id)
    rel = _involving(db, rel_id, org_id)
    if str(rel.inviter_organization_id) != org_id or rel.status != "invited":
        raise HTTPException(status_code=409, detail="Only an open invitation your organisation sent can be cancelled")
    rel.status = "cancelled"
    rel.invite_token_hash = None
    rel.ended_at = _now()
    rel.ended_by_name = user.name
    audit.record(db, "relationship.cancelled", f"Cancelled the invitation to {rel.invite_email}", actor=user,
                 entity_type="relationship", entity_id=str(rel.id), organization_id=org_id)
    db.commit()
    db.refresh(rel)
    return _out(db, rel, org_id)


@router.post("/relationships/{rel_id}/end", response_model=RelationshipOut)
def end(rel_id: str, payload: RelationshipEnd, user: models.User = Depends(require("organization.manage")),
        db: Session = Depends(get_db)):
    """Either side can end an active link. The other side is told why in
    its activity history."""
    org_id = str(user.organization_id)
    rel = _involving(db, rel_id, org_id)
    if rel.status != "active":
        raise HTTPException(status_code=409, detail="Only an active link can be ended")
    rel.status = "ended"
    rel.ended_at = _now()
    rel.ended_by_name = user.name
    rel.end_reason = payload.reason.strip()
    from app.api.routes.buyer import revoke_for_relationship  # buyer imports this module's neighbours
    revoke_for_relationship(db, rel, user.name, f"Link ended: {rel.end_reason}")
    db.flush()
    my_name = db.get(models.Organization, org_id).name
    _record_both(db, rel, "relationship.ended",
                 lambda o: (f"Ended the link with {_other_name(db, rel, o)}" if o == org_id
                            else f"{my_name} ended the link: {rel.end_reason}"), user)
    db.commit()
    db.refresh(rel)
    return _out(db, rel, org_id)
