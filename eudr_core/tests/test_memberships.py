"""Every way an account is created leaves exactly one active membership in
the user's own organisation, with the same role (plan section 10)."""
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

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

CSRF = {"X-Requested-With": "ala"}
PASSWORD = "membership-test-pass-2026"


def _memberships(user_id):
    with engine.connect() as conn:
        return conn.execute(
            text("SELECT organization_id::text AS org, role::text AS role, status "
                 "FROM organization_memberships WHERE user_id = :uid"),
            {"uid": user_id},
        ).all()


def _user_row(user_id):
    with engine.connect() as conn:
        return conn.execute(
            text("SELECT organization_id::text AS org, role::text AS role FROM users WHERE id = :uid"),
            {"uid": user_id},
        ).one()


def _assert_one_matching(user_id):
    rows = _memberships(user_id)
    u = _user_row(user_id)
    assert len(rows) == 1, rows
    assert (rows[0].org, rows[0].role, rows[0].status) == (u.org, u.role, "active")


def test_register_creates_admin_membership():
    c = TestClient(app, headers=CSRF)
    r = c.post("/api/v1/auth/register", json={
        "organization_name": "Membership Test Coop", "name": "Mem Admin",
        "email": f"mem-{uuid.uuid4().hex[:8]}@alatrace.test", "password": PASSWORD})
    assert r.status_code == 201, r.text
    _assert_one_matching(r.json()["user"]["id"])


def test_added_and_invited_users_get_memberships_in_the_admins_org():
    c = TestClient(app, headers=CSRF)
    r = c.post("/api/v1/auth/register", json={
        "organization_name": "Membership Test Exporter", "name": "Org Admin",
        "email": f"mem-{uuid.uuid4().hex[:8]}@alatrace.test", "password": PASSWORD})
    assert r.status_code == 201, r.text
    admin_org = r.json()["organization"]["id"]

    added = c.post("/api/v1/users", json={
        "name": "Field Agent", "email": f"agent-{uuid.uuid4().hex[:8]}@alatrace.test", "role": "field_agent"})
    assert added.status_code in (200, 201), added.text
    _assert_one_matching(added.json()["id"])
    assert _memberships(added.json()["id"])[0].org == admin_org

    invite_email = f"rev-{uuid.uuid4().hex[:8]}@alatrace.test"
    invited = c.post("/api/v1/users/invite", json={
        "name": "Reviewer", "email": invite_email, "role": "compliance_reviewer"})
    assert invited.status_code == 201, invited.text
    with engine.connect() as conn:
        uid = conn.execute(text("SELECT id::text FROM users WHERE email = :e"), {"e": invite_email}).scalar_one()
    _assert_one_matching(uid)
    assert _memberships(uid)[0].org == admin_org


def test_no_user_is_left_without_a_membership():
    with engine.connect() as conn:
        orphans = conn.execute(text(
            "SELECT count(*) FROM users u WHERE NOT EXISTS ("
            "SELECT 1 FROM organization_memberships m "
            "WHERE m.user_id = u.id AND m.organization_id = u.organization_id)")).scalar_one()
    assert orphans == 0


def test_role_changes_and_deactivation_follow_through_to_the_membership():
    c = TestClient(app, headers=CSRF)
    r = c.post("/api/v1/auth/register", json={
        "organization_name": "Membership Sync Exporter", "name": "Sync Admin",
        "email": f"mem-{uuid.uuid4().hex[:8]}@alatrace.test", "password": PASSWORD})
    assert r.status_code == 201, r.text
    member = c.post("/api/v1/users", json={
        "name": "Staff", "email": f"staff-{uuid.uuid4().hex[:8]}@alatrace.test", "role": "exporter_staff"})
    uid = member.json()["id"]

    assert c.patch(f"/api/v1/users/{uid}", json={"role": "compliance_reviewer"}).status_code == 200
    assert _memberships(uid)[0].role == "compliance_reviewer"
    _assert_one_matching(uid)

    assert c.patch(f"/api/v1/users/{uid}", json={"is_active": False}).status_code == 200
    assert _memberships(uid)[0].status == "suspended"

    assert c.patch(f"/api/v1/users/{uid}", json={"is_active": True}).status_code == 200
    assert _memberships(uid)[0].status == "active"
    assert len(_memberships(uid)) == 1
