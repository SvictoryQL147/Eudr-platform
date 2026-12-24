from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth import (
    check_password_or_dummy,
    clear_session_cookie,
    Actor,
    acting_as,
    client_ip,
    create_access_token,
    find_token,
    get_current_user,
    hash_password,
    issue_token,
    set_session_cookie,
    verify_password,
)
from app.config import Settings, get_settings
from app.database import get_db
from app.models import core as models
from app.permissions import ROLE_LABELS, permissions_for, require
from app.schemas.core import (
    AcceptInviteIn,
    ChangePasswordIn,
    ForgotPasswordIn,
    GoogleSignInIn,
    InviteIn,
    InviteInfoOut,
    InviteOut,
    LoginIn,
    MembershipInvitationOut,
    MeOut,
    OrganizationChoiceOut,
    OrganizationOut,
    RegisterIn,
    ResetPasswordIn,
    SwitchOrganizationIn,
    TokenOut,
    UserCreate,
    UserOut,
    UserUpdate,
)
from app.services import audit, email
from app.services.rate_limit import check_login_allowed, check_reset_allowed, record_attempt

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
users_router = APIRouter(prefix="/api/v1/users", tags=["users"])

RESET_TTL = timedelta(hours=1)
INVITE_TTL = timedelta(days=7)


def _pending_invites(db: Session, user_ids: list[str]) -> set[str]:
    if not user_ids:
        return set()
    rows = (db.query(models.AuthToken.user_id)
            .filter(models.AuthToken.user_id.in_(user_ids), models.AuthToken.purpose == "invite",
                    models.AuthToken.used_at.is_(None), models.AuthToken.expires_at > datetime.now(timezone.utc)).all())
    return {str(r[0]) for r in rows}


def _user_out(u: models.User, pending: set[str] | None = None) -> UserOut:
    out = UserOut.model_validate(u)
    # Google-only accounts have no password but have signed in.
    out.has_login = u.password_hash is not None or u.last_login_at is not None
    out.invite_pending = pending is not None and str(u.id) in pending
    return out


def _check_password_strength(password: str, settings: Settings, email_addr: str = "") -> None:
    if len(password) < settings.password_min_length:
        raise HTTPException(status_code=422, detail=f"Use at least {settings.password_min_length} characters")
    if password.lower() in {"password123", "1234567890", "qwertyuiop", "eudrexport", "alatrace123"}:
        raise HTTPException(status_code=422, detail="That password is too common")
    if email_addr and password.lower() == email_addr.lower():
        raise HTTPException(status_code=422, detail="Don't use your email as your password")



def _role_value(role) -> str:
    return role.value if hasattr(role, "value") else str(role)


def _primary_membership(db: Session, user: models.User) -> models.OrganizationMembership | None:
    return db.query(models.OrganizationMembership).filter(
        models.OrganizationMembership.user_id == user.id,
        models.OrganizationMembership.organization_id == user.organization_id,
    ).first()


def _ensure_primary_membership(db: Session, user: models.User) -> None:
    """Create the compatibility membership in the same transaction as a new user."""
    if _primary_membership(db, user) is None:
        db.add(models.OrganizationMembership(
            user_id=user.id,
            organization_id=user.organization_id,
            role=_role_value(user.role),
            status="active" if user.is_active else "suspended",
        ))


def _sync_primary_membership(db: Session, user: models.User) -> None:
    """Keep the primary membership's role and status in step with the legacy
    users.role / users.is_active fields, which are still what sign-in and
    permissions read during the transition (plan section 4)."""
    membership = _primary_membership(db, user)
    if membership is None:
        _ensure_primary_membership(db, user)
        return
    membership.role = _role_value(user.role)
    if membership.status in ("active", "suspended"):
        membership.status = "active" if user.is_active else "suspended"


def _first_actor(db: Session, user: models.User) -> Actor | None:
    """Where a fresh sign-in lands: the home organisation if the person is
    still an active member there, otherwise their oldest active membership."""
    actor = acting_as(db, user)
    if actor is not None:
        return actor
    other = (db.query(models.OrganizationMembership)
             .filter(models.OrganizationMembership.user_id == str(user.id),
                     models.OrganizationMembership.status == "active")
             .order_by(models.OrganizationMembership.created_at).first())
    return acting_as(db, user, other.organization_id) if other else None


def _signed_in(user: models.User, db: Session, settings: Settings, response: Response) -> TokenOut:
    """Issues the session. An Actor keeps the organisation it is acting for
    (password change, switching); a plain User starts at _first_actor."""
    if not isinstance(user, Actor):
        actor = _first_actor(db, user)
        if actor is None:
            raise HTTPException(status_code=403, detail="Your account isn't active in any organisation. Ask an admin to add you again.")
        user = actor
    token = create_access_token(user, settings)
    set_session_cookie(response, token, settings)
    org = db.get(models.Organization, user.organization_id)
    return TokenOut(
        access_token=token,
        user=_user_out(user),
        organization=OrganizationOut.model_validate(org),
        permissions=permissions_for(user.role),
    )


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterIn, request: Request, response: Response, db: Session = Depends(get_db),
             settings: Settings = Depends(get_settings)):
    """Creates a new organization (an exporter, aggregator or cooperative)
    and its first admin user, and signs them in."""
    _check_password_strength(payload.password, settings, payload.email)
    if db.query(models.User).filter(func.lower(models.User.email) == payload.email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    db.info["ip"] = client_ip(request)
    org = models.Organization(name=payload.organization_name.strip())
    db.add(org)
    db.flush()
    user = models.User(
        organization_id=org.id,
        name=payload.name.strip(),
        email=payload.email,
        role=models.UserRole.ADMIN,
        password_hash=hash_password(payload.password),
        is_active=True,
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()
    _ensure_primary_membership(db, user)
    db.info["actor"] = user
    db.commit()
    db.refresh(user)
    return _signed_in(user, db, settings, response)


@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, request: Request, response: Response, db: Session = Depends(get_db),
          settings: Settings = Depends(get_settings)):
    email_addr = payload.email.strip().lower()
    ip = client_ip(request)
    db.info["ip"] = ip
    check_login_allowed(db, settings, email_addr, ip)
    user = db.query(models.User).filter(func.lower(models.User.email) == email_addr).first()
    ok = check_password_or_dummy(payload.password, user.password_hash if user else None)
    if not ok or user is None or not user.is_active:
        record_attempt(db, email_addr, ip, "login", False)
        db.commit()
        raise HTTPException(status_code=401, detail="Wrong email or password")
    record_attempt(db, email_addr, ip, "login", True)
    db.info["audit_disabled"] = True  # last_login_at isn't worth an "updated" row
    user.last_login_at = datetime.now(timezone.utc)
    db.flush()
    db.info["audit_disabled"] = False
    audit.record(db, "auth.login", "Signed in", actor=user, entity_type="user", entity_id=str(user.id))
    db.commit()
    db.refresh(user)
    return _signed_in(user, db, settings, response)


def _verify_google(credential: str, settings: Settings) -> dict:
    """Checks the ID token's signature, audience, issuer and expiry with
    Google's public keys. Returns its claims."""
    if not settings.google_client_id:
        raise HTTPException(status_code=404, detail="Google sign-in isn't set up on this server")
    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token

    try:
        claims = id_token.verify_oauth2_token(credential, google_requests.Request(), settings.google_client_id)
    except ValueError:
        raise HTTPException(status_code=401, detail="Google sign-in failed. Try again.")
    if claims.get("iss") not in ("accounts.google.com", "https://accounts.google.com"):
        raise HTTPException(status_code=401, detail="Google sign-in failed. Try again.")
    if not claims.get("email") or not claims.get("email_verified"):
        raise HTTPException(status_code=401, detail="Your Google account's email isn't verified")
    return claims


@router.post("/google", response_model=TokenOut)
def google_sign_in(payload: GoogleSignInIn, request: Request, response: Response, db: Session = Depends(get_db),
                   settings: Settings = Depends(get_settings)):
    """Signs in with a Google account whose verified email matches a user.
    With organization_name and no matching user, creates a new company
    account with this person as its admin (no password; they can set one
    later with "Forgot password")."""
    ip = client_ip(request)
    db.info["ip"] = ip
    claims = _verify_google(payload.credential, settings)
    email_addr = claims["email"].strip().lower()
    check_login_allowed(db, settings, email_addr, ip)
    user = db.query(models.User).filter(func.lower(models.User.email) == email_addr).first()

    if user is None:
        if not payload.organization_name:
            raise HTTPException(status_code=404, detail="no_account")
        org = models.Organization(name=payload.organization_name.strip())
        db.add(org)
        db.flush()
        user = models.User(
            organization_id=org.id,
            name=(claims.get("name") or email_addr.split("@")[0]).strip()[:255],
            email=email_addr,
            role=models.UserRole.ADMIN,
            password_hash=None,
            is_active=True,
            last_login_at=datetime.now(timezone.utc),
        )
        db.add(user)
        db.flush()
        _ensure_primary_membership(db, user)
        db.info["actor"] = user
        db.commit()
        db.refresh(user)
        return _signed_in(user, db, settings, response)

    if payload.organization_name:
        raise HTTPException(status_code=409, detail="An account with this email already exists. Sign in instead.")
    if not user.is_active:
        record_attempt(db, email_addr, ip, "login", False)
        db.commit()
        raise HTTPException(status_code=401, detail="This account has been deactivated")
    record_attempt(db, email_addr, ip, "login", True)
    db.info["audit_disabled"] = True
    user.last_login_at = datetime.now(timezone.utc)
    # A pending invitation is answered by proving the email with Google.
    db.query(models.AuthToken).filter(
        models.AuthToken.user_id == user.id, models.AuthToken.purpose == "invite", models.AuthToken.used_at.is_(None)
    ).update({"used_at": datetime.now(timezone.utc)}, synchronize_session=False)
    db.flush()
    db.info["audit_disabled"] = False
    audit.record(db, "auth.login", "Signed in with Google", actor=user, entity_type="user", entity_id=str(user.id))
    db.commit()
    db.refresh(user)
    return _signed_in(user, db, settings, response)


@router.post("/logout", status_code=204)
def logout(settings: Settings = Depends(get_settings)):
    out = Response(status_code=204)
    clear_session_cookie(out, settings)
    return out


@router.post("/logout-everywhere", status_code=204)
def logout_everywhere(user: models.User = Depends(get_current_user),
                      db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    db.info["audit_disabled"] = True
    user.session_version = (user.session_version or 0) + 1
    db.flush()
    db.info["audit_disabled"] = False
    audit.record(db, "auth.logout_all", "Signed out of every device", entity_type="user", entity_id=str(user.id))
    db.commit()
    out = Response(status_code=204)
    clear_session_cookie(out, settings)
    return out


@router.get("/me", response_model=MeOut)
def me(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    org = db.get(models.Organization, user.organization_id)
    return MeOut(user=_user_out(user), organization=OrganizationOut.model_validate(org),
                 permissions=permissions_for(user.role))


@router.get("/organizations", response_model=list[OrganizationChoiceOut])
def my_organizations(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Every organisation this person can act for right now."""
    rows = (db.query(models.OrganizationMembership, models.Organization)
            .join(models.Organization, models.Organization.id == models.OrganizationMembership.organization_id)
            .filter(models.OrganizationMembership.user_id == str(user.id),
                    models.OrganizationMembership.status == "active")
            .order_by(models.Organization.name).all())
    home = str(user.home_organization_id if isinstance(user, Actor) else user.organization_id)
    out = []
    for m, org in rows:
        try:
            role = models.UserRole(m.role)
        except ValueError:
            continue
        out.append(OrganizationChoiceOut(id=str(org.id), name=org.name, role=role.value, role_label=ROLE_LABELS[role],
                                         is_current=str(org.id) == str(user.organization_id), is_home=str(org.id) == home))
    if not out:  # an account from before memberships: only its home organisation
        org = db.get(models.Organization, user.organization_id)
        out.append(OrganizationChoiceOut(id=str(org.id), name=org.name, role=_role_value(user.role),
                                         role_label=ROLE_LABELS[user.role], is_current=True, is_home=True))
    return out


@router.get("/invitations", response_model=list[MembershipInvitationOut])
def my_invitations(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Invitations to join other organisations' teams."""
    rows = (db.query(models.OrganizationMembership, models.Organization)
            .join(models.Organization, models.Organization.id == models.OrganizationMembership.organization_id)
            .filter(models.OrganizationMembership.user_id == str(user.id),
                    models.OrganizationMembership.status == "invited")
            .order_by(models.OrganizationMembership.created_at.desc()).all())
    out = []
    for m, org in rows:
        role = models.UserRole(m.role)
        out.append(MembershipInvitationOut(id=str(m.id), organization_id=str(org.id), organization_name=org.name,
                                           role=role.value, role_label=ROLE_LABELS[role], created_at=m.created_at))
    return out


def _my_invitation(db: Session, user, membership_id: str) -> models.OrganizationMembership:
    try:
        m = db.get(models.OrganizationMembership, membership_id)
    except Exception:
        m = None
    if m is None or str(m.user_id) != str(user.id) or m.status != "invited":
        raise HTTPException(status_code=404, detail="Invitation not found")
    return m


@router.post("/invitations/{membership_id}/accept", response_model=OrganizationChoiceOut)
def accept_membership(membership_id: str, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    m = _my_invitation(db, user, membership_id)
    m.status = "active"
    base = user.user if isinstance(user, Actor) else user
    db.flush()
    joined = acting_as(db, base, m.organization_id)
    audit.record(db, "user.invite_accepted", "Accepted the invitation and joined", actor=joined,
                 entity_type="user", entity_id=str(base.id))
    db.commit()
    org = db.get(models.Organization, m.organization_id)
    role = models.UserRole(m.role)
    return OrganizationChoiceOut(id=str(org.id), name=org.name, role=role.value, role_label=ROLE_LABELS[role],
                                 is_current=False, is_home=False)


@router.post("/invitations/{membership_id}/decline", status_code=204)
def decline_membership(membership_id: str, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    m = _my_invitation(db, user, membership_id)
    m.status = "revoked"
    audit.record(db, "user.invite_declined", f"{user.name} declined the invitation", entity_type="user",
                 entity_id=str(user.id), organization_id=str(m.organization_id))
    db.commit()


@router.post("/switch-organization", response_model=TokenOut)
def switch_organization(payload: SwitchOrganizationIn, response: Response,
                        user: models.User = Depends(get_current_user), db: Session = Depends(get_db),
                        settings: Settings = Depends(get_settings)):
    """Acts for another organisation the person belongs to. The new session
    is issued only after checking an active membership there; the answer is
    the same 404 whether the organisation doesn't exist or they aren't in it."""
    base = user.user if isinstance(user, Actor) else user
    target = acting_as(db, base, payload.organization_id.strip())
    if target is None:
        raise HTTPException(status_code=404, detail="You aren't a member of that organisation")
    if target.organization_id != str(user.organization_id):
        org_from = db.get(models.Organization, user.organization_id)
        org_to = db.get(models.Organization, target.organization_id)
        # One event in each organisation's history, each by its own actor.
        audit.record(db, "auth.switch_organization", f"Switched to {org_to.name}", actor=user,
                     entity_type="user", entity_id=str(base.id))
        audit.record(db, "auth.switch_organization", f"Switched in from {org_from.name}", actor=target,
                     entity_type="user", entity_id=str(base.id))
        db.commit()
    return _signed_in(target, db, settings, response)


@router.post("/change-password", response_model=TokenOut)
def change_password(payload: ChangePasswordIn, response: Response, user: models.User = Depends(get_current_user),
                    db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Your current password is wrong")
    _check_password_strength(payload.new_password, settings, user.email)
    if verify_password(payload.new_password, user.password_hash):
        raise HTTPException(status_code=422, detail="Choose a password you haven't used here")
    db.info["audit_disabled"] = True
    user.password_hash = hash_password(payload.new_password)
    user.session_version = (user.session_version or 0) + 1  # ends other sessions
    db.flush()
    db.info["audit_disabled"] = False
    audit.record(db, "auth.password_change", "Changed their password", entity_type="user", entity_id=str(user.id))
    db.commit()
    db.refresh(user.user if isinstance(user, Actor) else user)
    return _signed_in(user, db, settings, response)  # keep this browser signed in


@router.post("/forgot-password", status_code=202)
def forgot_password(payload: ForgotPasswordIn, request: Request, db: Session = Depends(get_db),
                    settings: Settings = Depends(get_settings)):
    """Always answers the same way, whether or not the email has an account,
    so this can't be used to find out who's a customer."""
    email_addr = payload.email.strip().lower()
    ip = client_ip(request)
    db.info["ip"] = ip
    generic = {"detail": "If that email has an account, a reset link is on its way."}
    if not check_reset_allowed(db, settings, email_addr, ip):
        return generic
    record_attempt(db, email_addr, ip, "reset", True)
    user = db.query(models.User).filter(func.lower(models.User.email) == email_addr).first()
    if user is not None and user.is_active and user.password_hash:
        raw = issue_token(db, user, "reset", RESET_TTL)
        audit.record(db, "auth.reset_requested", "Asked for a password reset link", actor=user,
                     entity_type="user", entity_id=str(user.id))
        db.commit()
        email.send_password_reset(settings, user.email, user.name, f"{settings.app_url.rstrip('/')}/reset-password?token={raw}")
    else:
        db.commit()
    return generic


@router.post("/reset-password")
def reset_password(payload: ResetPasswordIn, request: Request, db: Session = Depends(get_db),
                   settings: Settings = Depends(get_settings)):
    tok = find_token(db, payload.token, "reset")
    if tok is None:
        raise HTTPException(status_code=400, detail="This reset link is invalid or has expired. Ask for a new one.")
    user = db.get(models.User, tok.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=400, detail="This reset link is invalid or has expired. Ask for a new one.")
    _check_password_strength(payload.password, settings, user.email)
    db.info.update(ip=client_ip(request), audit_disabled=True)
    tok.used_at = datetime.now(timezone.utc)
    user.password_hash = hash_password(payload.password)
    user.session_version = (user.session_version or 0) + 1
    # Counts as a good sign-in for the lockout, so a reset really unlocks
    # the account (the lockout message tells people to reset).
    record_attempt(db, user.email, client_ip(request), "login", True)
    db.flush()
    db.info["audit_disabled"] = False
    audit.record(db, "auth.password_reset", "Reset their password with an emailed link", actor=user, entity_type="user", entity_id=str(user.id))
    db.commit()
    return {"detail": "Password updated. Sign in with your new password."}


@router.get("/invite/{token}", response_model=InviteInfoOut)
def invite_info(token: str, db: Session = Depends(get_db)):
    tok = find_token(db, token, "invite")
    user = db.get(models.User, tok.user_id) if tok else None
    if user is None or not user.is_active:
        raise HTTPException(status_code=404, detail="This invitation is invalid or has expired. Ask your admin to resend it.")
    org = db.get(models.Organization, user.organization_id)
    return InviteInfoOut(email=user.email, name=user.name, organization_name=org.name, role=ROLE_LABELS[user.role])


@router.post("/accept-invite", response_model=TokenOut)
def accept_invite(payload: AcceptInviteIn, request: Request, response: Response, db: Session = Depends(get_db),
                  settings: Settings = Depends(get_settings)):
    tok = find_token(db, payload.token, "invite")
    user = db.get(models.User, tok.user_id) if tok else None
    if user is None or not user.is_active:
        raise HTTPException(status_code=400, detail="This invitation is invalid or has expired. Ask your admin to resend it.")
    _check_password_strength(payload.password, settings, user.email)
    db.info.update(ip=client_ip(request), audit_disabled=True)
    tok.used_at = datetime.now(timezone.utc)
    user.password_hash = hash_password(payload.password)
    user.last_login_at = datetime.now(timezone.utc)
    db.flush()
    db.info["audit_disabled"] = False
    audit.record(db, "user.invite_accepted", "Accepted their invitation and joined", actor=user, entity_type="user", entity_id=str(user.id))
    db.commit()
    db.refresh(user)
    return _signed_in(user, db, settings, response)


# --- Team ----------------------------------------------------------------------


def _parse_role(role: str) -> models.UserRole:
    try:
        return models.UserRole(role)
    except ValueError:
        raise HTTPException(status_code=422, detail=f"Unknown role {role}")


def _send_invite(db: Session, settings: Settings, admin: models.User, target: models.User) -> InviteOut:
    raw = issue_token(db, target, "invite", INVITE_TTL)
    db.commit()
    url = f"{settings.app_url.rstrip('/')}/accept-invite?token={raw}"
    org = db.get(models.Organization, admin.organization_id)
    sent = email.send_invite(settings, target.email, target.name, admin.name, org.name, ROLE_LABELS[target.role], url)
    db.refresh(target)
    return InviteOut(user=_user_out(target, {str(target.id)}), email_sent=sent, invite_url=None if sent else url)


@users_router.get("", response_model=list[UserOut])
def list_users(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (db.query(models.User).filter(models.User.organization_id == user.organization_id)
            .order_by(models.User.created_at).all())
    pending = _pending_invites(db, [str(u.id) for u in rows])
    out = [_user_out(u, pending) for u in rows]
    visitors = (db.query(models.User, models.OrganizationMembership)
                .join(models.OrganizationMembership, models.OrganizationMembership.user_id == models.User.id)
                .filter(models.OrganizationMembership.organization_id == str(user.organization_id),
                        models.User.organization_id != str(user.organization_id),
                        models.OrganizationMembership.status != "revoked")
                .order_by(models.OrganizationMembership.created_at).all())
    return out + [_member_out(u, m) for u, m in visitors]


@users_router.post("/invite", response_model=InviteOut, status_code=status.HTTP_201_CREATED)
def invite_user(payload: InviteIn, admin: models.User = Depends(require("users.manage")),
                db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    """Adds a team member and emails them a link to set their password."""
    role = _parse_role(payload.role)
    existing = db.query(models.User).filter(func.lower(models.User.email) == payload.email).first()
    if existing is not None:
        return _invite_existing(db, settings, admin, existing, role)
    target = models.User(organization_id=admin.organization_id, name=payload.name.strip(), email=payload.email,
                         role=role, password_hash=None, is_active=True)
    db.add(target)
    db.flush()
    _ensure_primary_membership(db, target)
    db.flush()
    return _send_invite(db, settings, admin, target)


def _membership_in(db: Session, user_id, org_id) -> models.OrganizationMembership | None:
    return (db.query(models.OrganizationMembership)
            .filter(models.OrganizationMembership.user_id == str(user_id),
                    models.OrganizationMembership.organization_id == str(org_id)).first())


def _member_out(u: models.User, m: models.OrganizationMembership) -> UserOut:
    """A person who joined this team from another organisation: role and
    status come from their membership here, not from their account."""
    out = _user_out(u)
    out.organization_id = str(m.organization_id)
    out.role = m.role
    out.is_active = m.status == "active"
    out.invite_pending = m.status == "invited"
    out.member_elsewhere = True
    return out


def _invite_existing(db: Session, settings: Settings, admin, target: models.User, role: models.UserRole) -> InviteOut:
    """Someone who already has an account elsewhere joins this team through a
    membership. Their account, password and home organisation don't change."""
    if not target.is_active:
        raise HTTPException(status_code=409, detail="This account is deactivated in its own organisation")
    m = _membership_in(db, target.id, admin.organization_id)
    if m is not None and m.status == "revoked":
        # Declined or withdrawn before: invite again on the same row.
        m.status = "invited"
        m.role = role.value
    elif m is not None:
        detail = {"active": "This person is already in your team",
                  "invited": "This person already has an invitation. They can accept it from their account menu.",
                  }.get(m.status, "This person was removed from your team. Reactivate them from the team list.")
        raise HTTPException(status_code=409, detail=detail)
    else:
        m = models.OrganizationMembership(user_id=str(target.id), organization_id=str(admin.organization_id),
                                          role=role.value, status="invited")
        db.add(m)
    db.flush()
    audit.record(db, "user.invite", f"Invited {target.email}, who has an account elsewhere, as {ROLE_LABELS[role]}",
                 actor=admin, entity_type="user", entity_id=str(target.id))
    db.commit()
    org = db.get(models.Organization, admin.organization_id)
    url = f"{settings.app_url.rstrip('/')}/invitations"
    sent = email.send_membership_invite(settings, target.email, target.name, admin.name, org.name, ROLE_LABELS[role], url)
    return InviteOut(user=_member_out(target, m), email_sent=sent, invite_url=None if sent else url)


def _team_member(db: Session, admin: models.User, user_id: str):
    """(user, membership) for someone in the admin's active organisation.
    membership is None for people whose account belongs to this
    organisation; for people who joined from elsewhere it is their
    membership here, which is all this team can change."""
    try:
        target = db.get(models.User, user_id)
    except Exception:
        target = None
    if target is None:
        raise HTTPException(status_code=404, detail="User not found")
    if str(target.organization_id) == str(admin.organization_id):
        return target, None
    m = _membership_in(db, target.id, admin.organization_id)
    if m is None or m.status == "revoked":
        raise HTTPException(status_code=404, detail="User not found")
    return target, m


@users_router.post("/{user_id}/resend-invite", response_model=InviteOut)
def resend_invite(user_id: str, admin: models.User = Depends(require("users.manage")),
                  db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    target, m = _team_member(db, admin, user_id)
    if m is not None:
        raise HTTPException(status_code=422, detail="This person signs in with their own account; there's nothing to resend")
    if target.password_hash is not None:
        raise HTTPException(status_code=422, detail="This person has already set a password")
    return _send_invite(db, settings, admin, target)


@users_router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreate, admin: models.User = Depends(require("users.manage")),
                db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    """Adds a record-only team member (e.g. a field agent with no login).
    For people who need to sign in, use /users/invite."""
    role = _parse_role(payload.role)
    if db.query(models.User).filter(func.lower(models.User.email) == payload.email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    if payload.password:
        _check_password_strength(payload.password, settings, payload.email)
    user = models.User(organization_id=admin.organization_id, name=payload.name.strip(), email=payload.email,
                       role=role, password_hash=hash_password(payload.password) if payload.password else None,
                       is_active=True)
    db.add(user)
    db.flush()
    _ensure_primary_membership(db, user)
    db.commit()
    db.refresh(user)
    return _user_out(user)


@users_router.patch("/{user_id}", response_model=UserOut)
def update_user(user_id: str, payload: UserUpdate, admin: models.User = Depends(require("users.manage")),
                db: Session = Depends(get_db)):
    target, m = _team_member(db, admin, user_id)
    is_self = str(target.id) == str(admin.id)
    if m is not None:
        return _update_visitor(db, target, m, payload, is_self)
    if payload.role is not None:
        role = _parse_role(payload.role)
        if is_self and role != models.UserRole.ADMIN:
            raise HTTPException(status_code=422, detail="You can't remove your own admin role")
        target.role = role
        target.session_version = (target.session_version or 0) + 1  # new permissions apply now
    if payload.is_active is not None:
        if is_self and not payload.is_active:
            raise HTTPException(status_code=422, detail="You can't deactivate yourself")
        target.is_active = payload.is_active
        if not payload.is_active:
            target.session_version = (target.session_version or 0) + 1
    _sync_primary_membership(db, target)
    db.commit()
    db.refresh(target)
    return _user_out(target, _pending_invites(db, [str(target.id)]))


def _update_visitor(db: Session, target: models.User, m: models.OrganizationMembership, payload: UserUpdate,
                    is_self: bool) -> UserOut:
    """Changes only the membership in this organisation. Every request
    reads the membership, so the change applies at once."""
    if payload.role is not None:
        role = _parse_role(payload.role)
        if is_self and role != models.UserRole.ADMIN:
            raise HTTPException(status_code=422, detail="You can't remove your own admin role")
        old = m.role
        m.role = role.value
        if old != m.role:
            audit.record(db, "user.update", f"Changed {target.name}'s role here to {ROLE_LABELS[role]}",
                         entity_type="user", entity_id=str(target.id))
    if payload.is_active is not None:
        if is_self and not payload.is_active:
            raise HTTPException(status_code=422, detail="You can't deactivate yourself")
        new = ("active" if payload.is_active else "suspended") if m.status != "invited" else (
            "invited" if payload.is_active else "revoked")
        if new != m.status:
            m.status = new
            audit.record(db, "user.reactivate" if payload.is_active else "user.deactivate",
                         f"{'Reactivated' if payload.is_active else 'Removed'} {target.name} in this organisation",
                         entity_type="user", entity_id=str(target.id))
    db.commit()
    db.refresh(m)
    return _member_out(target, m)


@users_router.patch("/{user_id}/deactivate", response_model=UserOut)
def deactivate_user(user_id: str, admin: models.User = Depends(require("users.manage")), db: Session = Depends(get_db)):
    return update_user(user_id, UserUpdate(is_active=False), admin, db)
