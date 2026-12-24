"""Due diligence statements covering many declared shipments: quantity and
12-month limits, the reference reaching the declaration, history kept,
permissions and isolation between organisations. Needs Postgres+PostGIS."""
import uuid
from datetime import date, timedelta

import pytest
from sqlalchemy import text

from tests.test_real_database_integration import (  # noqa: F401  (fixtures)
    _register,
    agent_id,
    anon,
    client,
    db,
    fake_screening,
    pytestmark,
    session,
)

BASE = "/api/v1/dds-statements"


_plot = {"n": 0}


def _chain(client, agent_id, weight=480):
    """A clean supply chain on its own plot (the duplicate-boundary rule
    rightly blocks two shipments drawn from the same polygon)."""
    _plot["n"] += 1
    d = 0.01 * _plot["n"]
    farmer_id = client.post("/api/v1/farmers", json={
        "full_name": f"Test Farmer {_plot['n']}", "phone_number": "+2348011111111",
        "national_id_number": f"NIN{uuid.uuid4().hex[:9].upper()}", "community": "Idanre", "state": "Ondo"}).json()["id"]
    ring = [[5.11 + d, 7.11], [5.112 + d, 7.11], [5.112 + d, 7.112], [5.11 + d, 7.112]]
    farm_id = client.post("/api/v1/farms", json={"farmer_id": farmer_id, "name": "Plot", "polygon_ring": ring}).json()["id"]
    client.post("/api/v1/documents", json={"document_type": "land_title", "linked_to_type": "farmer",
                                           "linked_to_id": farmer_id, "object_key": "customary-agreement-ref-001"})
    client.post("/api/v1/harvests", json={"farm_id": farm_id, "harvest_date": "2026-06-01", "quantity_kg": 500})
    collection_id = client.post("/api/v1/collection-events", json={
        "farm_id": farm_id, "agent_user_id": agent_id, "weight_kg": weight, "location_recorded": True}).json()["id"]
    batch_id = client.post("/api/v1/batches", json={
        "output_kg": weight, "inputs": [{"collection_event_id": collection_id, "quantity_kg": weight}]}).json()["id"]
    return client.post("/api/v1/shipments", json={
        "destination_country": "Netherlands", "buyer_name": "ACME BV", "reference": f"SHP-{_plot['n']}",
        "batch_ids": [batch_id]}).json()["id"]


def _declared(client, agent_id, weight=480):
    from tests.test_declarations_and_waivers import sign_risk_assessment
    from tests.test_real_database_integration import _screen
    sid = _chain(client, agent_id, weight)
    _screen(client, sid)
    client.post("/api/v1/documents", json={"document_type": "export_certificate", "linked_to_type": "shipment",
                                           "linked_to_id": sid, "object_key": "cert-ref-002"})
    sign_risk_assessment(client, sid)
    r = client.post(f"/api/v1/shipments/{sid}/declare")
    assert r.status_code in (200, 201), r.text
    return sid


def _statement(client, kg=1000, **extra):
    body = {"reference_number": f"25NG{uuid.uuid4().hex[:8].upper()}", "verification_number": "VER123",
            "operator_name": "Rotterdam Cocoa Importers BV", "declared_quantity_kg": kg,
            "submitted_on": date.today().isoformat(), **extra}
    r = client.post(BASE, json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_one_statement_covers_several_shipments_until_its_quantity_is_used(client, agent_id, fake_screening):
    st = _statement(client, kg=1000)
    assert st["state"] == "active" and st["remaining_kg"] == 1000
    assert st["covers_until"] == (date.today() + timedelta(days=365)).isoformat()

    s1, s2, s3 = (_declared(client, agent_id) for _ in range(3))  # 480 kg each
    r = client.post(f"{BASE}/{st['id']}/allocations", json={"shipment_id": s1})
    assert r.status_code == 201, r.text
    r = client.post(f"{BASE}/{st['id']}/allocations", json={"shipment_id": s2})
    body = r.json()
    assert body["allocated_kg"] == 960 and body["remaining_kg"] == 40 and body["shipment_count"] == 2
    assert body["state"] == "expiring"  # over 90% used

    # The third shipment doesn't fit: a new statement is needed for the rest.
    r = client.post(f"{BASE}/{st['id']}/allocations", json={"shipment_id": s3})
    assert r.status_code == 422 and "40.000 kg left" in r.json()["detail"]

    # Part of it can still use what's left.
    r = client.post(f"{BASE}/{st['id']}/allocations", json={"shipment_id": s3, "quantity_kg": 40})
    assert r.status_code == 201 and r.json()["state"] == "exhausted"

    # The reference reaches each declaration, so existing screens show it.
    listed = {s["id"]: s for s in client.get("/api/v1/shipments").json()}
    assert listed[s1]["dds_reference"] == st["reference_number"]


def test_a_shipment_cannot_be_counted_beyond_its_own_net_mass(client, agent_id, fake_screening):
    sid = _declared(client, agent_id)
    a = _statement(client, kg=5000)
    assert client.post(f"{BASE}/{a['id']}/allocations", json={"shipment_id": sid, "quantity_kg": 600}).status_code == 422
    assert client.post(f"{BASE}/{a['id']}/allocations", json={"shipment_id": sid}).status_code == 201
    # Already counted against this statement.
    assert client.post(f"{BASE}/{a['id']}/allocations", json={"shipment_id": sid}).status_code == 422


def test_only_declared_shipments_of_the_same_commodity_can_be_counted(client, agent_id, fake_screening):
    st = _statement(client, kg=5000)
    draft = _chain(client, agent_id)
    r = client.post(f"{BASE}/{st['id']}/allocations", json={"shipment_id": draft})
    assert r.status_code == 422 and "Declare this shipment first" in r.json()["detail"]

    rubber = _statement(client, kg=5000, commodity="rubber")
    sid = _declared(client, agent_id)
    r = client.post(f"{BASE}/{rubber['id']}/allocations", json={"shipment_id": sid})
    assert r.status_code == 422 and "covers rubber" in r.json()["detail"]


def test_period_rules(client):
    today = date.today()
    too_long = {"reference_number": "LONG1", "declared_quantity_kg": 10, "submitted_on": today.isoformat(),
                "covers_until": (today + timedelta(days=400)).isoformat()}
    assert client.post(BASE, json=too_long).status_code == 422
    future = {"reference_number": "FUT1", "declared_quantity_kg": 10,
              "submitted_on": (today + timedelta(days=3)).isoformat()}
    assert client.post(BASE, json=future).status_code == 422
    # A statement whose 12 months have passed can't take new shipments.
    old = _statement(client, kg=100, submitted_on=(today - timedelta(days=400)).isoformat(),
                     covers_until=(today - timedelta(days=40)).isoformat())
    assert old["state"] == "expired"


def test_expired_statement_refuses_allocations(client, agent_id, fake_screening):
    today = date.today()
    old = _statement(client, kg=5000, submitted_on=(today - timedelta(days=380)).isoformat(),
                     covers_until=(today - timedelta(days=15)).isoformat())
    sid = _declared(client, agent_id)
    r = client.post(f"{BASE}/{old['id']}/allocations", json={"shipment_id": sid})
    assert r.status_code == 409 and "period ended" in r.json()["detail"]


def test_releasing_and_withdrawing_keep_the_history(client, agent_id, fake_screening, db):
    st = _statement(client, kg=2000)
    sid = _declared(client, agent_id)
    alloc = client.post(f"{BASE}/{st['id']}/allocations", json={"shipment_id": sid}).json()["allocations"][0]

    r = client.post(f"{BASE}/{st['id']}/allocations/{alloc['id']}/release", json={"reason": "Entered against the wrong statement"})
    assert r.status_code == 200
    body = r.json()
    assert body["allocated_kg"] == 0 and body["allocations"][0]["released_at"] is not None
    listed = {s["id"]: s for s in client.get("/api/v1/shipments").json()}
    assert listed[sid]["dds_reference"] is None  # reference taken back off

    # It can now be counted against the right statement.
    right = _statement(client, kg=2000)
    assert client.post(f"{BASE}/{right['id']}/allocations", json={"shipment_id": sid}).status_code == 201

    r = client.post(f"{BASE}/{st['id']}/withdraw", json={"reason": "Importer replaced it"})
    assert r.status_code == 200 and r.json()["state"] == "withdrawn"
    assert client.post(f"{BASE}/{st['id']}/allocations", json={"shipment_id": sid}).status_code == 409

    with pytest.raises(Exception):
        db.execute(text("DELETE FROM dds_statements WHERE id = :i"), {"i": st["id"]})
        db.commit()
    db.rollback()

    history = client.get("/api/v1/audit", params={"entity_id": st["id"]})
    assert history.status_code == 200, history.text
    actions = {e["action"] for e in history.json()}
    assert {"dds_statement.create", "dds_statement.allocation_released", "dds_statement.withdrawn"} <= actions, actions


def test_duplicate_reference_is_refused(client):
    st = _statement(client, kg=10)
    r = client.post(BASE, json={"reference_number": st["reference_number"], "declared_quantity_kg": 5,
                                "submitted_on": date.today().isoformat()})
    assert r.status_code == 409


def test_staff_can_read_but_not_record_statements(client, anon):
    st = _statement(client, kg=10)
    email = f"staff{uuid.uuid4().hex[:6]}@coop.ng"
    client.post("/api/v1/users", json={"name": "Staff", "email": email, "role": "exporter_staff",
                                       "password": "staff-password-77"})
    from fastapi.testclient import TestClient
    from app.main import app
    staff = TestClient(app)
    token = staff.post("/api/v1/auth/login", json={"email": email, "password": "staff-password-77"}).json()["access_token"]
    h = {"Authorization": f"Bearer {token}"}
    assert staff.get(f"{BASE}/{st['id']}", headers=h).status_code == 200
    assert staff.post(BASE, headers=h, json={"reference_number": "X1", "declared_quantity_kg": 1,
                                              "submitted_on": date.today().isoformat()}).status_code == 403


def test_another_organisation_cannot_see_or_use_a_statement(client, agent_id, fake_screening):
    st = _statement(client, kg=5000)
    sid = _declared(client, agent_id)
    from fastapi.testclient import TestClient
    from app.main import app
    other = TestClient(app)
    data, _ = _register(other, org_name="Other Exporter Ltd")
    h = {"Authorization": f"Bearer {data['access_token']}"}
    assert other.get(f"{BASE}/{st['id']}", headers=h).status_code == 404
    assert st["id"] not in [s["id"] for s in other.get(BASE, headers=h).json()]
    own = other.post(BASE, headers=h, json={"reference_number": "OTHER1", "declared_quantity_kg": 5000,
                                             "submitted_on": date.today().isoformat()}).json()
    # Another organisation's shipment can't be counted against your statement.
    r = other.post(f"{BASE}/{own['id']}/allocations", headers=h, json={"shipment_id": sid})
    assert r.status_code == 404
