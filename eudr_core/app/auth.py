"""
Authentication and tenant scoping.

Sessions: the dashboard signs in and receives an httpOnly cookie that
JavaScript can't read. API clients can still send the same JWT as an
`Authorization: Bearer` header. Cookie-authenticated writes must carry an
`X-Requested-With` header — browsers won't add custom headers to
cross-site form posts, so this blocks CSRF on top of SameSite=Lax.

Each token carries the user's `session_version`; changing or resetting a
password bumps it, which ends every other session at once.

`get_owned` loads an org-owned row by id and returns 404 (not 403) for
rows belonging to another organization, so the API never confirms that
someone else's id exists.
"""
import hashlib
import os
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.models import core as models

_bearer = HTTPBearer(auto_error=False)
CSRF_HEADER = "x-requested-with"
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str | None) -> bool:
    if not password_hash:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


# A real hash to compare against when the email doesn't exist, so a wrong
# email takes as long as a wrong password (no account enumeration by timing).
_DUMMY_HASH = hash_password("timing-equaliser-not-a-password")


def check_password_or_dummy(password: str, password_hash: str | None) -> bool:
    if not password_hash:
        verify_password(password, _DUMMY_HASH)
        return False
    return verify_password(password, password_hash)


def create_access_token(user: models.User, settings: Settings) -> str:
    """A session for `user`. Pass an Actor to keep the organisation it is
    acting for; a plain User gets a session for its home organisation."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "org": str(user.organization_id),
        "role": user.role.value if hasattr(user.role, "value") else str(user.role),
        "sv": int(user.session_version or 0),
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expires_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def _cookie_secure(settings: Settings) -> bool:
    # Also forced on in production, so a missing EUDR_APP_URL can't send the
    # session cookie over plain http.
    return settings.app_url.lower().startswith("https://") or settings.environment == "production"


def set_session_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        settings.cookie_name,
        token,
        max_age=settings.jwt_expires_minutes * 60,
        httponly=True,
        secure=_cookie_secure(settings),
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(settings.cookie_name, path="/", httponly=True, secure=_cookie_secure(settings), samesite="lax")


def client_ip(request: Request | None) -> str | None:
    """The caller's IP, for rate limits and the audit log.

    X-Forwarded-For is only trusted behind a proxy that overwrites it (Vercel
    does; set EUDR_TRUST_FORWARDED_FOR=true for another such proxy).
    Otherwise anyone could send a fake header and dodge the per-IP limits."""
    if request is None:
        return None
    if os.environ.get("VERCEL") or os.environ.get("EUDR_TRUST_FORWARDED_FOR", "").lower() in ("1", "true", "yes"):
        for header in ("x-real-ip", "x-forwarded-for"):
            value = request.headers.get(header)
            if value:
                return value.split(",")[0].strip()[:64]
    return request.client.host[:64] if request.client else None


class Actor:
    """The signed-in person, acting for one organisation.

    A person can belong to several organisations (organization_memberships).
    The session names the one they are acting for; `organization_id` and
    `role` here come from that membership, so every route that scopes by
    `user.organization_id` or checks `user.role` follows the active
    organisation without knowing about memberships.

    Everything else reads and writes through to the User row. The two
    acting fields can't be set: users.organization_id stays the person's
    home organisation and is never changed by switching.
    """

    __slots__ = ("user", "organization_id", "role", "membership_id")

    def __init__(self, user: models.User, organization_id: str, role: models.UserRole, membership_id: str | None):
        object.__setattr__(self, "user", user)
        object.__setattr__(self, "organization_id", str(organization_id))
        object.__setattr__(self, "role", role)
        object.__setattr__(self, "membership_id", membership_id)

    @property
    def home_organization_id(self) -> str:
        return str(self.user.organization_id)

    def __getattr__(self, name):
        return getattr(object.__getattribute__(self, "user"), name)

    def __setattr__(self, name, value):
        if name in Actor.__slots__:
            raise AttributeError(f"{name} is fixed for this session; switch organisation instead")
        setattr(self.user, name, value)

    def __repr__(self) -> str:
        return f"<Actor user={self.user.id} org={self.organization_id} role={self.role}>"


def active_membership(db: Session, user_id: str, organization_id: str) -> models.OrganizationMembership | None:
    return (
        db.query(models.OrganizationMembership)
        .filter(
            models.OrganizationMembership.user_id == str(user_id),
            models.OrganizationMembership.organization_id == str(organization_id),
            models.OrganizationMembership.status == "active",
        )
        .first()
    )


def acting_as(db: Session, user: models.User, organization_id: str | None = None) -> Actor | None:
    """The Actor for `user` in `organization_id` (default: home), or None
    when they have no active membership there.

    One fallback keeps existing accounts working: a person with no
    membership row at all in their home organisation acts there with their
    users.role. A suspended or removed membership never falls back."""
    org_id = str(organization_id or user.organization_id)
    try:
        org_id = str(uuid.UUID(org_id))
    except ValueError:
        return None
    membership = active_membership(db, user.id, org_id)
    if membership is not None:
        try:
            role = models.UserRole(membership.role)
        except ValueError:
            return None
        return Actor(user, org_id, role, str(membership.id))
    if org_id == str(user.organization_id):
        any_row = (
            db.query(models.OrganizationMembership.id)
            .filter(
                models.OrganizationMembership.user_id == str(user.id),
                models.OrganizationMembership.organization_id == org_id,
            )
            .first()
        )
        if any_row is None:
            return Actor(user, org_id, user.role, None)
    return None


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> models.User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not signed in or session expired",
        headers={"WWW-Authenticate": "Bearer"},
    )
    token = credentials.credentials if credentials else None
    from_cookie = False
    if token is None:
        token = request.cookies.get(settings.cookie_name)
        from_cookie = token is not None
    if not token:
        raise unauthorized
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise unauthorized
    try:
        user = db.get(models.User, payload.get("sub"))
    except Exception:
        user = None
    if user is None or not user.is_active or int(payload.get("sv", 0)) != int(user.session_version or 0):
        raise unauthorized
    if from_cookie and request.method not in _SAFE_METHODS and not request.headers.get(CSRF_HEADER):
        raise HTTPException(status_code=403, detail="Missing X-Requested-With header")
    # The organisation is taken from the signed session and checked against
    # an active membership on every request; nothing the client sends
    # outside the token can choose it.
    actor = acting_as(db, user, payload.get("org"))
    if actor is None:
        raise unauthorized
    # The audit log reads the actor from here (see services/audit.py).
    db.info["actor"] = actor
    db.info["ip"] = client_ip(request)
    return actor


def require_roles(*roles: models.UserRole):
    def _checker(user: models.User = Depends(get_current_user)) -> models.User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="Your role can't do this")
        return user

    return _checker


# --- One-time tokens (password reset, invitations) -------------------------


def _hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def issue_token(db: Session, user: models.User, purpose: str, ttl: timedelta) -> str:
    """Creates a single-use token and returns the raw value (only its hash
    is stored). Older unused tokens for the same purpose are retired."""
    now = datetime.now(timezone.utc)
    db.query(models.AuthToken).filter(
        models.AuthToken.user_id == user.id,
        models.AuthToken.purpose == purpose,
        models.AuthToken.used_at.is_(None),
    ).update({models.AuthToken.used_at: now}, synchronize_session=False)
    raw = secrets.token_urlsafe(32)
    db.add(models.AuthToken(user_id=user.id, purpose=purpose, token_hash=_hash_token(raw), expires_at=now + ttl))
    return raw


def find_token(db: Session, raw: str, purpose: str) -> models.AuthToken | None:
    if not raw:
        return None
    tok = db.query(models.AuthToken).filter(models.AuthToken.token_hash == _hash_token(raw)).first()
    if tok is None or tok.purpose != purpose or tok.used_at is not None:
        return None
    if tok.expires_at < datetime.now(timezone.utc):
        return None
    return tok


# --- Tenant scoping -----------------------------------------------------------


def get_owned(db: Session, model, entity_id: str, user: models.User, label: str):
    """Load an org-owned row or 404. Works for any model with
    organization_id; for Harvest/CollectionEvent (scoped through their
    farm) use get_owned_via_farm."""
    try:
        obj = db.get(model, entity_id)
    except Exception:  # malformed UUID etc.
        obj = None
    if obj is None or str(obj.organization_id) != str(user.organization_id):
        raise HTTPException(status_code=404, detail=f"{label} {entity_id} not found")
    return obj


def get_owned_via_farm(db: Session, model, entity_id: str, user: models.User, label: str):
    try:
        obj = db.get(model, entity_id)
    except Exception:
        obj = None
    if obj is None or obj.farm is None or str(obj.farm.organization_id) != str(user.organization_id):
        raise HTTPException(status_code=404, detail=f"{label} {entity_id} not found")
    return obj
