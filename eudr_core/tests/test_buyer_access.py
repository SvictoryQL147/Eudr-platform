"""Buyer access (master prompt Phase 1-4): a connected buyer sees only the
shipments granted to them, with producer names hidden by default; access
stops when the grant is withdrawn, the link ends or the declaration is
withdrawn; one buyer never sees another's; every view is in the
supplier's history. Needs Postgres+PostGIS."""
import json
import uuid
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.database import engine
from app.main import app
from tests.test_dds_statements import _declared
from tests.test_real_database_integration import (  # noqa: F401  (fixtures)
    agent_id,
    anon,
    client,
    fake_screening,
    pytestmark,
    session,
)

CSRF = {"X-Requested-With": "ala"}
PASSWORD = "buyer-access-pass-2026"


def _org(name):
    c = TestClient(app, headers=CSRF)
    email = f"buy-{uuid.uuid4().hex[:10]}@alatrace.test"
    r = c.post("/api/v1/auth/register", json={"organization_name": name, "name": f"Admin of {name}",
                                              "email": email, "password": PASSWORD})
    assert r.status_code == 201, r.text
    return {"c": c, "email": email, "org": r.json()["organization"]["id"], "name": name}


def _connect(supplier_client, buyer):
    r = supplier_client.post("/api/v1/relationships", json={"email": buyer["email"], "their_side": "buyer",
                                                             "commodities": ["cocoa"]})
    assert r.status_code == 201, r.text
    token = parse_qs(urlparse(r.json()["invite_url"]).query)["token"][0]
    r = buyer["c"].post("/api/v1/relationships/accept", json={"token": token})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def _grant(supplier_client, sid, buyer, **opts):
    r = supplier_client.post(f"/api/v1/shipments/{sid}/grants",
                             json={"buyer_organization_id": buyer["org"], **opts})
    assert r.status_code == 201, r.text
    return r.json()


def _history(c, action):
    r = c.get("/api/v1/audit", params={"action": action})
    assert r.status_code == 200, r.text
    body = r.json()
    items = body["items"] if isinstance(body, dict) else body
    return [e for e in items if e["action"] == action]


@pytest.fixture()
def setup(client, agent_id, fake_screening):
    tag = uuid.uuid4().hex[:6]
    buyer = _org(f"Rotterdam Cocoa {tag}")
    other = _org(f"Hamburg Kakao {tag}")
    _connect(client, buyer)
    _connect(client, other)
    sid = _declared(client, agent_id)
    return {"s": client, "agent": agent_id, "buyer": buyer, "other": other, "sid": sid, "tag": tag}


def test_buyer_sees_granted_shipment_with_producers_hidden(setup):
    s, buyer, sid = setup["s"], setup["buyer"], setup["sid"]
    # Nothing is shared by connecting alone.
    assert buyer["c"].get("/api/v1/buyer/shipments").json() == []
    g = _grant(s, sid, buyer)
    assert g["include_documents"] and not g["show_producer_names"]

    sup = buyer["c"].get("/api/v1/buyer/suppliers").json()
    assert len(sup) == 1 and sup[0]["shipment_count"] == 1
    ships = buyer["c"].get("/api/v1/buyer/shipments").json()
    assert [x["grant_id"] for x in ships] == [g["id"]] and ships[0]["net_mass_kg"] == 480

    r = buyer["c"].get(f"/api/v1/buyer/shipments/{g['id']}")
    assert r.status_code == 200, r.text
    body = r.text
    assert "Test Farmer" not in body and "Producer 01" in body
    assert "national_id" not in body and "+2348011111111" not in body
    pack = r.json()["evidence_pack"]
    kinds = {d["type"] for d in pack["documents"]}
    assert "export_certificate" in kinds and "land_title" not in kinds  # farmer-linked file hidden
    assert pack["shared_view"]["producer_names"] == "hidden by the supplier"

    geo = buyer["c"].get(f"/api/v1/buyer/shipments/{g['id']}/geolocation.geojson")
    assert geo.status_code == 200 and "Test Farmer" not in geo.text

    # The supplier sees who opened what.
    seen = _history(s, "buyer.viewed_shipment")
    assert seen and seen[0]["summary"].startswith(buyer["name"])
    assert _history(s, "buyer.downloaded")
    listed = s.get(f"/api/v1/shipments/{sid}/grants").json()
    assert listed[0]["view_count"] == 1 and listed[0]["last_viewed_at"]


def test_names_and_farmer_documents_only_when_the_supplier_allows(setup):
    s, buyer, sid = setup["s"], setup["buyer"], setup["sid"]
    g = _grant(s, sid, buyer, show_producer_names=True)
    pack = buyer["c"].get(f"/api/v1/buyer/shipments/{g['id']}").json()["evidence_pack"]
    assert "Test Farmer" in json.dumps(pack)
    assert "land_title" in {d["type"] for d in pack["documents"]}

    other = setup["other"]
    g2 = _grant(s, sid, other, include_documents=False)
    pack2 = other["c"].get(f"/api/v1/buyer/shipments/{g2['id']}").json()["evidence_pack"]
    assert pack2["documents"] == [] and "Test Farmer" not in json.dumps(pack2)
    doc_id = next(d["id"] for d in pack["documents"] if d["type"] == "export_certificate")
    assert other["c"].get(f"/api/v1/buyer/shipments/{g2['id']}/documents/{doc_id}").status_code == 404


def test_one_buyer_never_sees_another_buyers_shipments(setup):
    s, buyer, other, sid = setup["s"], setup["buyer"], setup["other"], setup["sid"]
    g = _grant(s, sid, buyer)
    outsider = _org(f"Unrelated {setup['tag']}")
    for c in (other["c"], outsider["c"]):
        assert c.get(f"/api/v1/buyer/shipments/{g['id']}").status_code == 404
        assert c.get(f"/api/v1/buyer/shipments/{g['id']}/geolocation.geojson").status_code == 404
        assert c.get("/api/v1/buyer/shipments").json() == []
    assert outsider["c"].get("/api/v1/buyer/suppliers").json() == []
    # A buyer can't reach the supplier's own records or grant list.
    assert buyer["c"].get(f"/api/v1/shipments/{sid}").status_code == 404
    assert buyer["c"].get(f"/api/v1/shipments/{sid}/grants").status_code == 404
    assert buyer["c"].get(f"/api/v1/shipments/{sid}/evidence-pack").status_code == 404


def test_access_stops_when_withdrawn_ended_or_undeclared(setup):
    s, buyer, other, sid = setup["s"], setup["buyer"], setup["other"], setup["sid"]
    g = _grant(s, sid, buyer)
    r = s.post(f"/api/v1/shipments/{sid}/grants/{g['id']}/revoke", json={"reason": "Wrong buyer"})
    assert r.status_code == 200 and r.json()["revoked_at"]
    assert buyer["c"].get(f"/api/v1/buyer/shipments/{g['id']}").status_code == 404
    assert buyer["c"].get("/api/v1/buyer/shipments").json() == []
    assert s.post(f"/api/v1/shipments/{sid}/grants/{g['id']}/revoke", json={"reason": "again"}).status_code == 409

    # Granting again works; ending the link then revokes it.
    g2 = _grant(s, sid, buyer)
    rel = next(r for r in buyer["c"].get("/api/v1/relationships").json() if r["status"] == "active")
    assert buyer["c"].post(f"/api/v1/relationships/{rel['id']}/end", json={"reason": "Contract over"}).status_code == 200
    assert buyer["c"].get(f"/api/v1/buyer/shipments/{g2['id']}").status_code == 404
    revoked = next(x for x in s.get(f"/api/v1/shipments/{sid}/grants").json() if x["id"] == g2["id"])
    assert revoked["revoke_reason"] == "Link ended: Contract over"

    # Withdrawing the declaration hides the shipment from buyers until it's declared again.
    g3 = _grant(s, sid, other)
    w = s.post(f"/api/v1/shipments/{sid}/declaration/withdraw", json={"reason": "Correcting the weight"})
    assert w.status_code == 200, w.text
    assert other["c"].get(f"/api/v1/buyer/shipments/{g3['id']}").status_code == 404
    assert other["c"].get("/api/v1/buyer/shipments").json() == []


def test_rules_for_granting(setup, agent_id):
    s, buyer, sid = setup["s"], setup["buyer"], setup["sid"]
    outsider = _org(f"Not connected {setup['tag']}")
    r = s.post(f"/api/v1/shipments/{sid}/grants", json={"buyer_organization_id": outsider["org"]})
    assert r.status_code == 404, r.text
    _grant(s, sid, buyer)
    assert s.post(f"/api/v1/shipments/{sid}/grants", json={"buyer_organization_id": buyer["org"]}).status_code == 409
    from tests.test_dds_statements import _chain
    undeclared = _chain(s, agent_id)
    r = s.post(f"/api/v1/shipments/{undeclared}/grants", json={"buyer_organization_id": buyer["org"]})
    assert r.status_code == 422, r.text
    # Another company can't grant the supplier's shipment.
    assert buyer["c"].post(f"/api/v1/shipments/{sid}/grants",
                           json={"buyer_organization_id": buyer["org"]}).status_code == 404
    # Exporter staff can't share with buyers (compliance reviewers and admins can).
    email = f"st-{uuid.uuid4().hex[:6]}@alatrace.test"
    s.post("/api/v1/users", json={"name": "Staff", "email": email, "role": "exporter_staff", "password": PASSWORD})
    staff = TestClient(app, headers=CSRF)
    staff.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    r = staff.post(f"/api/v1/shipments/{sid}/grants", json={"buyer_organization_id": setup["other"]["org"]})
    assert r.status_code == 403, r.text


def test_buyer_sends_back_the_dds_reference(setup):
    s, buyer, sid = setup["s"], setup["buyer"], setup["sid"]
    g = _grant(s, sid, buyer)
    r = buyer["c"].post(f"/api/v1/buyer/shipments/{g['id']}/reference",
                        json={"dds_reference": "25NLABCD1234", "dds_verification_number": "VER9"})
    assert r.status_code == 200, r.text
    got = s.get(f"/api/v1/shipments/{sid}/grants").json()[0]
    assert (got["buyer_dds_reference"], got["buyer_dds_verification_number"]) == ("25NLABCD1234", "VER9")
    assert got["buyer_submitted_by_name"] == f"Admin of {buyer['name']}"
    assert _history(s, "buyer.sent_dds_reference")
    assert buyer["c"].get("/api/v1/buyer/shipments").json()[0]["my_dds_reference"] == "25NLABCD1234"
    # Someone else can't write to it.
    assert setup["other"]["c"].post(f"/api/v1/buyer/shipments/{g['id']}/reference",
                                    json={"dds_reference": "25NLXXXX0000"}).status_code == 404


def test_buyer_keeps_a_supplier_from_the_private_link(client, agent_id, fake_screening):
    s = client
    sid = _declared(s, agent_id)
    share = s.post(f"/api/v1/shipments/{sid}/shares", json={"recipient_name": "Importer", "expires_in_days": 30})
    assert share.status_code == 201, share.text
    token = share.json()["url"].rsplit("/", 1)[1]
    buyer = _org(f"Antwerp Cocoa {uuid.uuid4().hex[:6]}")

    r = buyer["c"].post("/api/v1/buyer/keep", json={"token": token})
    assert r.status_code == 201, r.text
    grant_id = r.json()["grant_id"]
    assert buyer["c"].get(f"/api/v1/buyer/shipments/{grant_id}").status_code == 200
    rel = s.get("/api/v1/relationships").json()
    assert rel[0]["status"] == "active" and rel[0]["partner"]["id"] == buyer["org"] and rel[0]["my_side"] == "supplier"
    assert any(e["summary"].startswith(buyer["name"]) for e in _history(s, "relationship.accepted"))
    grants = s.get(f"/api/v1/shipments/{sid}/grants").json()
    assert grants[0]["from_link"] and not grants[0]["show_producer_names"]

    # Keeping again doesn't duplicate anything.
    again = buyer["c"].post("/api/v1/buyer/keep", json={"token": token})
    assert again.status_code == 201 and again.json()["grant_id"] == grant_id
    assert len(s.get("/api/v1/relationships").json()) == 1

    # The supplier's own company can't keep its own link, and a revoked link is dead.
    assert s.post("/api/v1/buyer/keep", json={"token": token}).status_code == 422
    s.post(f"/api/v1/shipments/{sid}/shares/{share.json()['id']}/revoke")
    late = _org(f"Late Buyer {uuid.uuid4().hex[:6]}")
    assert late["c"].post("/api/v1/buyer/keep", json={"token": token}).status_code == 404
    # What was kept before stays.
    assert buyer["c"].get("/api/v1/buyer/shipments").json()[0]["grant_id"] == grant_id


def test_grants_cannot_be_deleted(setup):
    g = _grant(setup["s"], setup["sid"], setup["buyer"])
    with pytest.raises(Exception):
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM shipment_grants WHERE id = :id"), {"id": g["id"]})
