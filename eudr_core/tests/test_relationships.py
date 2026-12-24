"""Company profiles, supplier-buyer links, and joining a second team with an
existing account (master prompt Phase 1)."""
import uuid
from urllib.parse import parse_qs, urlparse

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
PASSWORD = "relationship-test-pass-2026"
BASE = "/api/v1/relationships"


def _register(org_name):
    c = TestClient(app, headers=CSRF)
    email = f"rel-{uuid.uuid4().hex[:10]}@alatrace.test"
    r = c.post("/api/v1/auth/register", json={
        "organization_name": org_name, "name": f"Admin of {org_name}", "email": email, "password": PASSWORD})
    assert r.status_code == 201, r.text
    return {"c": c, "email": email, "user_id": r.json()["user"]["id"], "org": r.json()["organization"]["id"],
            "name": org_name}


def _staff(org, role="exporter_staff"):
    """A second person in `org`, signed in."""
    email = f"staff-{uuid.uuid4().hex[:8]}@alatrace.test"
    r = org["c"].post("/api/v1/users", json={"name": "Staff Person", "email": email, "role": role,
                                              "password": PASSWORD})
    assert r.status_code == 201, r.text
    c = TestClient(app, headers=CSRF)
    assert c.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD}).status_code == 200
    return c


def _token(result):
    url = result["invite_url"]
    assert url, "email is configured in this environment; the test needs the link"
    return parse_qs(urlparse(url).query)["token"][0]


def _invite(frm, to_email, their_side="buyer", commodities=("cocoa",), **extra):
    r = frm["c"].post(BASE, json={"email": to_email, "their_side": their_side,
                                  "commodities": list(commodities), **extra})
    assert r.status_code == 201, r.text
    return r.json()


def _history(org, action):
    r = org["c"].get("/api/v1/audit", params={"action": action})
    assert r.status_code == 200, r.text
    body = r.json()
    items = body["items"] if isinstance(body, dict) else body
    return [e for e in items if e["action"] == action]


@pytest.fixture()
def orgs():
    tag = uuid.uuid4().hex[:6]
    return {"exp": _register(f"Ondo Exports {tag}"), "imp": _register(f"Rotterdam Cocoa {tag}"),
            "out": _register(f"Unrelated Ltd {tag}")}


# --- Profile --------------------------------------------------------------------


def test_company_profile(orgs):
    imp = orgs["imp"]
    p = imp["c"].get("/api/v1/organization").json()
    assert p["organization_type"] == "exporter" and p["verification_status"] == "unverified"
    r = imp["c"].patch("/api/v1/organization", json={"organization_type": "importer", "country_code": "nl",
                                                     "verification_status": "verified"})
    assert r.status_code == 200, r.text
    p = r.json()
    assert (p["organization_type"], p["organization_type_label"], p["country_code"]) == ("importer", "EU importer", "NL")
    assert p["verification_status"] == "unverified"  # only the platform team sets this
    assert imp["c"].patch("/api/v1/organization", json={"country_code": "Netherlands"}).status_code == 422
    assert imp["c"].patch("/api/v1/organization", json={"organization_type": "bank"}).status_code == 422
    assert _staff(imp).patch("/api/v1/organization", json={"country_code": "BE"}).status_code == 403


# --- Inviting and accepting -----------------------------------------------------


def test_invite_and_accept_by_emailed_link(orgs):
    exp, imp = orgs["exp"], orgs["imp"]
    imp["c"].patch("/api/v1/organization", json={"organization_type": "importer", "country_code": "NL"})
    res = _invite(exp, imp["email"], "buyer", ["cocoa", "coffee"], message="We ship from Lagos monthly.")
    assert res["relationship"]["status"] == "invited" and res["relationship"]["my_side"] == "supplier"
    assert res["relationship"]["partner"] is None and res["relationship"]["invite_email"] == imp["email"]

    incoming = imp["c"].get(f"{BASE}/incoming").json()
    assert len(incoming) == 1
    inv = incoming[0]
    assert inv["from_organization"]["name"] == exp["name"] and inv["my_side"] == "buyer"
    assert inv["commodities"] == ["cocoa", "coffee"] and inv["message"] == "We ship from Lagos monthly."

    r = imp["c"].post(f"{BASE}/accept", json={"token": _token(res)})
    assert r.status_code == 200, r.text
    rel = r.json()
    assert rel["status"] == "active" and rel["my_side"] == "buyer"
    assert rel["partner"]["name"] == exp["name"] and rel["invite_email"] is None  # not the inviter

    mine = exp["c"].get(BASE).json()
    assert len(mine) == 1 and mine[0]["status"] == "active" and mine[0]["my_side"] == "supplier"
    partner = mine[0]["partner"]
    assert partner == {"id": imp["org"], "name": imp["name"], "organization_type": "importer",
                       "organization_type_label": "EU importer", "country_code": "NL",
                       "verification_status": "unverified"}

    assert _history(exp, "relationship.accepted") and _history(imp, "relationship.accepted")
    assert imp["c"].get(f"{BASE}/incoming").json() == []

    # The link works once.
    assert imp["c"].post(f"{BASE}/accept", json={"token": _token(res)}).status_code == 404


def test_supplier_side_invitation_accepted_from_the_list(orgs):
    """A buyer can invite a supplier, and the invitee can accept from the
    app without the email link."""
    exp, imp = orgs["exp"], orgs["imp"]
    res = _invite(imp, exp["email"], "supplier")
    assert res["relationship"]["my_side"] == "buyer"
    inv = exp["c"].get(f"{BASE}/incoming").json()[0]
    r = exp["c"].post(f"{BASE}/{inv['id']}/accept")
    assert r.status_code == 200, r.text
    assert r.json()["my_side"] == "supplier" and r.json()["partner"]["id"] == imp["org"]


def test_decline_and_cancel(orgs):
    exp, imp = orgs["exp"], orgs["imp"]
    res = _invite(exp, imp["email"])
    inv = imp["c"].get(f"{BASE}/incoming").json()[0]
    assert imp["c"].post(f"{BASE}/{inv['id']}/decline").status_code == 204
    assert exp["c"].get(BASE).json()[0]["status"] == "declined"
    assert _history(exp, "relationship.declined")
    assert imp["c"].post(f"{BASE}/accept", json={"token": _token(res)}).status_code == 404

    res2 = _invite(exp, imp["email"])
    # A second open invitation to the same person on the same side is refused.
    r = exp["c"].post(BASE, json={"email": imp["email"], "their_side": "buyer", "commodities": ["cocoa"]})
    assert r.status_code == 409, r.text
    r = exp["c"].post(f"{BASE}/{res2['relationship']['id']}/cancel")
    assert r.status_code == 200 and r.json()["status"] == "cancelled"
    assert imp["c"].post(f"{BASE}/accept", json={"token": _token(res2)}).status_code == 404
    assert imp["c"].get(f"{BASE}/incoming").json() == []


def test_rules_for_accepting(orgs):
    exp, imp, out = orgs["exp"], orgs["imp"], orgs["out"]
    # Inviting someone in your own organisation is refused.
    assert exp["c"].post(BASE, json={"email": exp["email"], "their_side": "buyer",
                                     "commodities": ["cocoa"]}).status_code == 422
    # The inviting organisation can't accept its own link (e.g. a forwarded email).
    res = _invite(exp, f"buyer-{uuid.uuid4().hex[:6]}@example.test")
    r = exp["c"].post(f"{BASE}/accept", json={"token": _token(res)})
    assert r.status_code == 422, r.text
    # Only admins accept on behalf of their organisation.
    assert _staff(imp).post(f"{BASE}/accept", json={"token": _token(res)}).status_code == 403
    # An invitation addressed to someone else can't be accepted from the list.
    res_imp = _invite(exp, imp["email"])
    assert out["c"].post(f"{BASE}/{res_imp['relationship']['id']}/accept").status_code == 404
    assert out["c"].post(f"{BASE}/{res_imp['relationship']['id']}/decline").status_code == 404
    # But the emailed link can be forwarded within the other company.
    assert imp["c"].post(f"{BASE}/accept", json={"token": _token(res)}).status_code == 200
    # Connected already in this direction: a second link is refused.
    r = imp["c"].post(f"{BASE}/accept", json={"token": _token(res_imp)})
    assert r.status_code == 409, r.text


def test_expired_invitation(orgs):
    exp, imp = orgs["exp"], orgs["imp"]
    res = _invite(exp, imp["email"])
    with engine.begin() as conn:
        conn.execute(text("UPDATE organization_relationships SET invite_expires_at = now() - interval '1 day' "
                          "WHERE id = :id"), {"id": res["relationship"]["id"]})
    assert imp["c"].get(f"{BASE}/incoming").json() == []
    assert imp["c"].post(f"{BASE}/accept", json={"token": _token(res)}).status_code == 410


# --- Ending, visibility, history --------------------------------------------------


def test_either_side_can_end_and_outsiders_see_nothing(orgs):
    exp, imp, out = orgs["exp"], orgs["imp"], orgs["out"]
    res = _invite(exp, imp["email"])
    rel_id = imp["c"].post(f"{BASE}/accept", json={"token": _token(res)}).json()["id"]

    # An unrelated organisation sees no trace of it and can't act on it.
    assert out["c"].get(BASE).json() == []
    assert out["c"].post(f"{BASE}/{rel_id}/end", json={"reason": "Not ours"}).status_code == 404
    assert out["c"].post(f"{BASE}/{rel_id}/cancel").status_code == 404
    # Non-admins of a member organisation can read but not end it.
    staff = _staff(exp)
    assert len(staff.get(BASE).json()) == 1
    assert staff.post(f"{BASE}/{rel_id}/end", json={"reason": "Not mine to end"}).status_code == 403

    r = imp["c"].post(f"{BASE}/{rel_id}/end", json={"reason": "We stopped buying from this region"})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "ended" and r.json()["ended_by_name"] == f"Admin of {imp['name']}"
    told = _history(exp, "relationship.ended")
    assert told and told[0]["summary"] == f"{imp['name']} ended the link: We stopped buying from this region"
    assert exp["c"].post(f"{BASE}/{rel_id}/end", json={"reason": "again please"}).status_code == 409
    # Ended links stay on record for both.
    assert exp["c"].get(BASE, params={"state": "ended"}).json()[0]["id"] == rel_id

    # And can be re-established with a fresh invitation.
    res2 = _invite(exp, imp["email"])
    assert imp["c"].post(f"{BASE}/accept", json={"token": _token(res2)}).status_code == 200


def test_relationships_cannot_be_deleted(orgs):
    exp, imp = orgs["exp"], orgs["imp"]
    res = _invite(exp, imp["email"])
    with pytest.raises(Exception):
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM organization_relationships WHERE id = :id"),
                         {"id": res["relationship"]["id"]})


def test_validation(orgs):
    exp = orgs["exp"]
    for body in ({"email": "not-an-email", "their_side": "buyer"},
                 {"email": "a@b.test", "their_side": "partner"},
                 {"email": "a@b.test", "their_side": "buyer", "commodities": ["gold"]},
                 {"email": "a@b.test", "their_side": "buyer", "commodities": []}):
        assert exp["c"].post(BASE, json=body).status_code == 422, body


# --- Joining a second team with an existing account -------------------------------


def test_existing_account_joins_another_team(orgs):
    exp, imp = orgs["exp"], orgs["imp"]
    r = imp["c"].post("/api/v1/users/invite", json={"name": "Ignored", "email": exp["email"],
                                                     "role": "compliance_reviewer"})
    assert r.status_code == 201, r.text
    member = r.json()["user"]
    assert member["member_elsewhere"] and member["invite_pending"] and not member["is_active"]
    assert member["name"] == f"Admin of {exp['name']}"  # their own name, not the one typed

    # Not a member until they accept.
    assert {o["id"] for o in exp["c"].get("/api/v1/auth/organizations").json()} == {exp["org"]}
    assert exp["c"].post("/api/v1/auth/switch-organization", json={"organization_id": imp["org"]}).status_code == 404
    again = imp["c"].post("/api/v1/users/invite", json={"name": "Someone", "email": exp["email"], "role": "admin"})
    assert again.status_code == 409

    invitations = exp["c"].get("/api/v1/auth/invitations").json()
    assert [(i["organization_name"], i["role"]) for i in invitations] == [(imp["name"], "compliance_reviewer")]
    # Nobody else can answer it.
    assert imp["c"].post(f"/api/v1/auth/invitations/{invitations[0]['id']}/accept").status_code == 404

    r = exp["c"].post(f"/api/v1/auth/invitations/{invitations[0]['id']}/accept")
    assert r.status_code == 200, r.text
    assert {o["id"] for o in exp["c"].get("/api/v1/auth/organizations").json()} == {exp["org"], imp["org"]}
    r = exp["c"].post("/api/v1/auth/switch-organization", json={"organization_id": imp["org"]})
    assert r.status_code == 200 and "compliance.review" in r.json()["permissions"]
    team = {u["id"]: u for u in imp["c"].get("/api/v1/users").json()}
    assert team[exp["user_id"]]["is_active"] and not team[exp["user_id"]]["invite_pending"]
    assert _history(imp, "user.invite_accepted")


def test_declining_a_team_invitation(orgs):
    exp, imp = orgs["exp"], orgs["imp"]
    imp["c"].post("/api/v1/users/invite", json={"name": "Someone", "email": exp["email"], "role": "exporter_staff"})
    inv = exp["c"].get("/api/v1/auth/invitations").json()[0]
    assert exp["c"].post(f"/api/v1/auth/invitations/{inv['id']}/decline").status_code == 204
    assert exp["c"].get("/api/v1/auth/invitations").json() == []
    assert exp["user_id"] not in {u["id"] for u in imp["c"].get("/api/v1/users").json()}
    # A declined invitation can be sent again.
    assert imp["c"].post("/api/v1/users/invite", json={"name": "Someone", "email": exp["email"],
                                                        "role": "field_agent"}).status_code == 201
    assert [i["role"] for i in exp["c"].get("/api/v1/auth/invitations").json()] == ["field_agent"]
