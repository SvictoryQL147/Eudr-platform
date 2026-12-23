"""Continue with Google: token checks, sign-in, new company sign-up,
deactivated users and pending invitations. Google's token verification is
replaced with a stub; everything else runs against the real database."""
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.config import Settings, get_settings
from app.database import engine
from app.main import app


def _db_ok():
    try:
        with engine.connect() as c:
            c.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _db_ok(), reason="No reachable Postgres+PostGIS")

CLIENT_ID = "test-client.apps.googleusercontent.com"
CSRF = {"X-Requested-With": "ala"}


@pytest.fixture
def google(monkeypatch):
    """Tokens are "tok:<email>:v:..." (verified) or "tok:<email>:u:..."."""
    base = get_settings()
    app.dependency_overrides[get_settings] = lambda: Settings(**{**base.model_dump(), "google_client_id": CLIENT_ID})

    def fake_verify(token, _request, audience):
        assert audience == CLIENT_ID
        if not token.startswith("tok:"):
            raise ValueError("bad token")
        parts = token.split(":")
        return {"iss": "https://accounts.google.com", "email": parts[1], "email_verified": parts[2] == "v", "name": "Gina Google"}

    from google.oauth2 import id_token

    monkeypatch.setattr(id_token, "verify_oauth2_token", fake_verify)
    yield
    app.dependency_overrides.pop(get_settings, None)


def _email():
    return f"{uuid.uuid4().hex[:10]}@gmail.test"


def _tok(email, verified=True):
    return f"tok:{email}:{'v' if verified else 'u'}:" + "x" * 20


def test_new_google_user_without_company_is_told_to_create_one(google):
    r = TestClient(app).post("/api/v1/auth/google", json={"credential": _tok(_email())})
    assert r.status_code == 404
    assert r.json()["detail"] == "no_account"


def test_google_sign_up_creates_company_and_admin_then_signs_in_again(google):
    email = _email()
    c = TestClient(app)
    r = c.post("/api/v1/auth/google", json={"credential": _tok(email), "organization_name": "Google Cocoa Ltd"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["user"]["email"] == email
    assert body["user"]["role"] == "admin"
    assert body["user"]["name"] == "Gina Google"
    assert body["organization"]["name"] == "Google Cocoa Ltd"
    with engine.connect() as conn:
        membership = conn.execute(
            text("SELECT role, status FROM organization_memberships WHERE user_id = :uid AND organization_id = :oid"),
            {"uid": body["user"]["id"], "oid": body["organization"]["id"]},
        ).one()
    assert membership.role == "admin"
    assert membership.status == "active"
    assert c.get("/api/v1/auth/me").status_code == 200

    # second visit: plain sign-in, same company
    c2 = TestClient(app)
    r = c2.post("/api/v1/auth/google", json={"credential": _tok(email)})
    assert r.status_code == 200, r.text
    assert r.json()["organization"]["id"] == body["organization"]["id"]

    # signing up again with the same email is refused
    r = TestClient(app).post("/api/v1/auth/google", json={"credential": _tok(email), "organization_name": "Another Co"})
    assert r.status_code == 409


def test_existing_password_user_can_continue_with_google(google):
    email = _email()
    c = TestClient(app)
    r = c.post("/api/v1/auth/register", json={"organization_name": "Pw Org", "name": "Pat Pw", "email": email, "password": "correct-horse-battery-1"})
    assert r.status_code == 201
    r = TestClient(app).post("/api/v1/auth/google", json={"credential": _tok(email.upper())})
    assert r.status_code == 200, r.text
    assert r.json()["user"]["email"] == email


def test_unverified_or_forged_tokens_are_refused(google):
    email = _email()
    assert TestClient(app).post("/api/v1/auth/google", json={"credential": _tok(email, verified=False), "organization_name": "X Org"}).status_code == 401
    assert TestClient(app).post("/api/v1/auth/google", json={"credential": "forged-" + "x" * 30, "organization_name": "X Org"}).status_code == 401


def test_deactivated_user_cannot_sign_in_with_google(google):
    admin = TestClient(app)
    admin_email = _email()
    admin.post("/api/v1/auth/google", json={"credential": _tok(admin_email), "organization_name": "Deact Org"})
    member_email = _email()
    r = admin.post("/api/v1/users/invite", json={"name": "Mo Member", "email": member_email, "role": "exporter_staff"}, headers=CSRF)
    assert r.status_code == 201, r.text
    member_id = r.json()["user"]["id"] if "user" in r.json() else None
    # invited member answers the invitation by proving the email with Google
    r = TestClient(app).post("/api/v1/auth/google", json={"credential": _tok(member_email)})
    assert r.status_code == 200, r.text
    member_id = member_id or r.json()["user"]["id"]
    r = admin.patch(f"/api/v1/users/{member_id}/deactivate", headers=CSRF)
    assert r.status_code in (200, 204), r.text
    r = TestClient(app).post("/api/v1/auth/google", json={"credential": _tok(member_email)})
    assert r.status_code == 401


def test_google_sign_in_is_off_without_a_client_id():
    r = TestClient(app).post("/api/v1/auth/google", json={"credential": "tok:a@b.test" + "x" * 20})
    assert r.status_code == 404
