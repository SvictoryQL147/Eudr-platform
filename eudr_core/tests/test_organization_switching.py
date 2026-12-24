"""One person in two organisations (master prompt, scenario 12).

The session names the organisation a person is acting for, and every
request checks it against an active membership. Records, permissions and
history follow that organisation; nothing leaks across.
"""
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.config import get_settings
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
PASSWORD = "switching-test-pass-2026"


def _register(org_name):
    c = TestClient(app, headers=CSRF)
    email = f"sw-{uuid.uuid4().hex[:10]}@alatrace.test"
    r = c.post("/api/v1/auth/register", json={
        "organization_name": org_name, "name": f"Admin of {org_name}", "email": email, "password": PASSWORD})
    assert r.status_code == 201, r.text
    body = r.json()
    return c, body["user"]["id"], body["organization"]["id"], email


def _farmer(client, name):
    r = client.post("/api/v1/farmers", json={
        "full_name": name, "phone_number": "+2348011111111",
        "national_id_number": f"NIN{uuid.uuid4().hex[:9].upper()}", "community": "Idanre", "state": "Ondo"})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _farmer_names(client):
    r = client.get("/api/v1/farmers")
    assert r.status_code == 200, r.text
    body = r.json()
    items = body["items"] if isinstance(body, dict) else body
    return {f["full_name"] for f in items}


def _add_membership(user_id, org_id, role, status="active"):
    with engine.begin() as conn:
        conn.execute(text(
            "INSERT INTO organization_memberships (id, user_id, organization_id, role, status) "
            "VALUES (:id, :u, :o, :r, :s)"), {"id": str(uuid.uuid4()), "u": user_id, "o": org_id, "r": role, "s": status})


def _set_status(user_id, org_id, status):
    with engine.begin() as conn:
        conn.execute(text("UPDATE organization_memberships SET status = :s WHERE user_id = :u AND organization_id = :o"),
                     {"s": status, "u": user_id, "o": org_id})


def _user_row(user_id):
    with engine.connect() as conn:
        return conn.execute(text("SELECT organization_id::text AS org, role::text AS role FROM users WHERE id = :u"),
                            {"u": user_id}).one()


@pytest.fixture()
def two_orgs():
    """Ada runs organisation A and is exporter staff in Bola's organisation B."""
    tag = uuid.uuid4().hex[:6]
    ada, ada_id, org_a, ada_email = _register(f"Ada Exports {tag}")
    bola, bola_id, org_b, _ = _register(f"Bola Cocoa {tag}")
    _add_membership(ada_id, org_b, "exporter_staff")
    return {"ada": ada, "ada_id": ada_id, "ada_email": ada_email, "org_a": org_a,
            "bola": bola, "bola_id": bola_id, "org_b": org_b, "tag": tag}


def test_lists_only_active_memberships(two_orgs):
    t = two_orgs
    r = t["ada"].get("/api/v1/auth/organizations")
    assert r.status_code == 200, r.text
    orgs = {o["id"]: o for o in r.json()}
    assert set(orgs) == {t["org_a"], t["org_b"]}
    assert orgs[t["org_a"]]["is_current"] and orgs[t["org_a"]]["is_home"] and orgs[t["org_a"]]["role"] == "admin"
    assert not orgs[t["org_b"]]["is_current"] and not orgs[t["org_b"]]["is_home"]
    assert orgs[t["org_b"]]["role"] == "exporter_staff"

    _set_status(t["ada_id"], t["org_b"], "suspended")
    assert {o["id"] for o in t["ada"].get("/api/v1/auth/organizations").json()} == {t["org_a"]}


def test_records_follow_the_active_organisation(two_orgs):
    t = two_orgs
    in_a = _farmer(t["ada"], f"Farmer in A {t['tag']}")
    in_b = _farmer(t["bola"], f"Farmer in B {t['tag']}")

    r = t["ada"].post("/api/v1/auth/switch-organization", json={"organization_id": t["org_b"]})
    assert r.status_code == 200, r.text
    assert r.json()["organization"]["id"] == t["org_b"]

    me = t["ada"].get("/api/v1/auth/me").json()
    assert me["organization"]["id"] == t["org_b"]
    assert me["user"]["role"] == "exporter_staff"
    assert "users.manage" not in me["permissions"] and "supply_chain.write" in me["permissions"]

    # Acting for B: B's farmers only; A's farmer is "not found", not "forbidden".
    names = _farmer_names(t["ada"])
    assert f"Farmer in B {t['tag']}" in names and f"Farmer in A {t['tag']}" not in names
    assert t["ada"].get(f"/api/v1/farmers/{in_a}").status_code == 404
    assert t["ada"].get(f"/api/v1/farmers/{in_b}").status_code == 200

    # What Ada adds while acting for B belongs to B.
    _farmer(t["ada"], f"Added by Ada for B {t['tag']}")
    assert f"Added by Ada for B {t['tag']}" in _farmer_names(t["bola"])

    # Switching back: A's records again, none of B's.
    r = t["ada"].post("/api/v1/auth/switch-organization", json={"organization_id": t["org_a"]})
    assert r.status_code == 200, r.text
    names = _farmer_names(t["ada"])
    assert f"Farmer in A {t['tag']}" in names
    assert not any(n.endswith(f"for B {t['tag']}") or n == f"Farmer in B {t['tag']}" for n in names)
    assert t["ada"].get(f"/api/v1/farmers/{in_b}").status_code == 404

    # Switching never rewrites the account's home organisation or role.
    row = _user_row(t["ada_id"])
    assert (row.org, row.role) == (t["org_a"], "admin")


def test_permissions_come_from_the_membership(two_orgs):
    t = two_orgs
    t["ada"].post("/api/v1/auth/switch-organization", json={"organization_id": t["org_b"]})
    # Admin at home, staff here: team management is refused on the server.
    r = t["ada"].post("/api/v1/users", json={"name": "Someone", "email": f"x-{t['tag']}@alatrace.test",
                                             "role": "field_agent"})
    assert r.status_code == 403, r.text
    assert t["ada"].post("/api/v1/users/invite", json={"name": "Someone", "email": f"y-{t['tag']}@alatrace.test",
                                                       "role": "field_agent"}).status_code == 403
    # Bola's team lists Ada as a member who joined from elsewhere. Bola can
    # change her role here; her own account and home role stay as they are.
    team = {u["id"]: u for u in t["bola"].get("/api/v1/users").json()}
    assert team[t["ada_id"]]["member_elsewhere"] and team[t["ada_id"]]["role"] == "exporter_staff"
    assert not team[t["bola_id"]]["member_elsewhere"]
    r = t["bola"].patch(f"/api/v1/users/{t['ada_id']}", json={"role": "compliance_reviewer"})
    assert r.status_code == 200, r.text
    assert r.json()["role"] == "compliance_reviewer"
    assert t["ada"].get("/api/v1/auth/me").json()["user"]["role"] == "compliance_reviewer"  # applies at once
    row = _user_row(t["ada_id"])
    assert (row.org, row.role) == (t["org_a"], "admin")
    # Removing her here ends her session here, not her account.
    assert t["bola"].patch(f"/api/v1/users/{t['ada_id']}", json={"is_active": False}).status_code == 200
    assert t["ada"].get("/api/v1/farmers").status_code == 401
    c = TestClient(app, headers=CSRF)
    assert c.post("/api/v1/auth/login", json={"email": t["ada_email"], "password": PASSWORD}).status_code == 200


def test_cannot_switch_into_an_organisation_without_membership(two_orgs):
    t = two_orgs
    _, _, org_c, _ = _register(f"Third Org {t['tag']}")
    for target in (org_c, str(uuid.uuid4()), "not-an-id"):
        r = t["ada"].post("/api/v1/auth/switch-organization", json={"organization_id": target})
        assert r.status_code == 404, (target, r.text)
    assert t["ada"].get("/api/v1/auth/me").json()["organization"]["id"] == t["org_a"]

    # Suspended membership: refused too.
    _set_status(t["ada_id"], t["org_b"], "suspended")
    assert t["ada"].post("/api/v1/auth/switch-organization",
                         json={"organization_id": t["org_b"]}).status_code == 404


def test_a_session_naming_another_organisation_is_rejected(two_orgs):
    """Even a correctly signed token is refused for an organisation the
    person isn't an active member of. No header or parameter chooses it."""
    t = two_orgs
    _, _, org_c, _ = _register(f"Fourth Org {t['tag']}")
    settings = get_settings()
    sv = 0
    now = datetime.now(timezone.utc)
    forged = jwt.encode({"sub": t["ada_id"], "org": org_c, "role": "admin", "sv": sv, "iat": now,
                         "exp": now + timedelta(minutes=10)}, settings.jwt_secret, algorithm="HS256")
    bare = TestClient(app)
    assert bare.get("/api/v1/farmers", headers={"Authorization": f"Bearer {forged}"}).status_code == 401

    # A client-sent organisation header changes nothing.
    r = t["ada"].get("/api/v1/auth/me", headers={"X-Organization-Id": t["org_b"]})
    assert r.json()["organization"]["id"] == t["org_a"]


def test_suspending_a_membership_ends_that_session(two_orgs):
    t = two_orgs
    assert t["ada"].post("/api/v1/auth/switch-organization",
                         json={"organization_id": t["org_b"]}).status_code == 200
    assert t["ada"].get("/api/v1/farmers").status_code == 200
    _set_status(t["ada_id"], t["org_b"], "suspended")
    assert t["ada"].get("/api/v1/farmers").status_code == 401


def test_sign_in_lands_on_an_active_membership(two_orgs):
    t = two_orgs
    c = TestClient(app, headers=CSRF)
    r = c.post("/api/v1/auth/login", json={"email": t["ada_email"], "password": PASSWORD})
    assert r.status_code == 200, r.text
    assert r.json()["organization"]["id"] == t["org_a"]

    # Suspended at home but active in B: she lands in B, not at home.
    _set_status(t["ada_id"], t["org_a"], "suspended")
    c2 = TestClient(app, headers=CSRF)
    r = c2.post("/api/v1/auth/login", json={"email": t["ada_email"], "password": PASSWORD})
    assert r.status_code == 200, r.text
    assert r.json()["organization"]["id"] == t["org_b"]
    assert r.json()["permissions"] and "users.manage" not in r.json()["permissions"]

    # No active membership anywhere: no session.
    _set_status(t["ada_id"], t["org_b"], "suspended")
    c3 = TestClient(app, headers=CSRF)
    r = c3.post("/api/v1/auth/login", json={"email": t["ada_email"], "password": PASSWORD})
    assert r.status_code == 403, r.text


def test_switching_is_recorded_in_both_histories(two_orgs):
    t = two_orgs
    t["ada"].post("/api/v1/auth/switch-organization", json={"organization_id": t["org_b"]})
    t["ada"].post("/api/v1/auth/switch-organization", json={"organization_id": t["org_a"]})

    def actions(client):
        r = client.get("/api/v1/audit", params={"action": "auth.switch_organization"})
        assert r.status_code == 200, r.text
        body = r.json()
        items = body["items"] if isinstance(body, dict) else body
        return [e for e in items if e["action"] == "auth.switch_organization"]

    a_name, b_name = f"Ada Exports {t['tag']}", f"Bola Cocoa {t['tag']}"
    in_b = actions(t["bola"])
    assert sorted(e["summary"] for e in in_b) == sorted([f"Switched in from {a_name}", f"Switched to {a_name}"])
    assert all(e["user_name"] == f"Admin of {a_name}" for e in in_b)
    in_a = actions(t["ada"])
    assert sorted(e["summary"] for e in in_a) == sorted([f"Switched to {b_name}", f"Switched in from {b_name}"])


def test_password_change_keeps_the_active_organisation(two_orgs):
    t = two_orgs
    t["ada"].post("/api/v1/auth/switch-organization", json={"organization_id": t["org_b"]})
    r = t["ada"].post("/api/v1/auth/change-password",
                      json={"current_password": PASSWORD, "new_password": "a-brand-new-pass-2026"})
    assert r.status_code == 200, r.text
    assert r.json()["organization"]["id"] == t["org_b"]
    assert t["ada"].get("/api/v1/auth/me").json()["organization"]["id"] == t["org_b"]


def test_documents_and_statements_stay_in_their_organisation(two_orgs):
    t = two_orgs
    farmer_b = _farmer(t["bola"], f"Doc farmer {t['tag']}")
    doc = t["bola"].post("/api/v1/documents", json={"document_type": "land_title", "linked_to_type": "farmer",
                                                    "linked_to_id": farmer_b, "object_key": "b-only-ref"})
    assert doc.status_code == 201, doc.text
    doc_id = doc.json()["id"]
    ref = f"25NG{uuid.uuid4().hex[:8].upper()}"
    st = t["bola"].post("/api/v1/dds-statements", json={
        "reference_number": ref, "operator_name": "B Importer BV", "declared_quantity_kg": 500,
        "submitted_on": datetime.now(timezone.utc).date().isoformat()})
    assert st.status_code == 201, st.text

    # Ada at home (A): neither exists for her.
    assert doc_id not in {d["id"] for d in t["ada"].get("/api/v1/documents").json()}
    assert t["ada"].get(f"/api/v1/documents/{doc_id}/link").status_code == 404
    assert t["ada"].get(f"/api/v1/dds-statements/{st.json()['id']}").status_code == 404
    assert ref not in {s["reference_number"] for s in t["ada"].get("/api/v1/dds-statements").json()}
    # A document can't be attached from A to B's farmer either.
    r = t["ada"].post("/api/v1/documents", json={"document_type": "land_title", "linked_to_type": "farmer",
                                                 "linked_to_id": farmer_b, "object_key": "cross-ref"})
    assert r.status_code == 404, r.text

    # Acting for B she reads both; as staff she can't record a statement.
    t["ada"].post("/api/v1/auth/switch-organization", json={"organization_id": t["org_b"]})
    assert doc_id in {d["id"] for d in t["ada"].get("/api/v1/documents").json()}
    assert ref in {s["reference_number"] for s in t["ada"].get("/api/v1/dds-statements").json()}
    r = t["ada"].post("/api/v1/dds-statements", json={
        "reference_number": f"25NG{uuid.uuid4().hex[:8].upper()}", "operator_name": "X", "declared_quantity_kg": 1,
        "submitted_on": datetime.now(timezone.utc).date().isoformat()})
    assert r.status_code == 403, r.text
