"""
Declarations (frozen evidence + lock + TRACES numbers), finding waivers and
the legality rule. Needs Postgres+PostGIS like the other integration tests.
"""
import uuid

import pytest
from sqlalchemy import text

from tests.test_real_database_integration import (  # noqa: F401  (fixtures)
    _clean_chain,
    _screen,
    agent_id,
    anon,
    client,
    db,
    fake_screening,
    pytestmark,
    session,
)


def _ready(client, agent_id):
    """A clean shipment: screened low risk, export certificate on file."""
    ids = _clean_chain(client, agent_id)
    _screen(client, ids["shipment_id"])
    client.post("/api/v1/documents", json={"document_type": "export_certificate", "linked_to_type": "shipment",
                                           "linked_to_id": ids["shipment_id"], "object_key": "cert-ref-001"})
    sign_risk_assessment(client, ids["shipment_id"])
    return ids


def sign_risk_assessment(client, shipment_id, conclusion="negligible"):
    from app.services.risk_assessment import CRITERIA

    r = client.post(f"/api/v1/shipments/{shipment_id}/risk-assessments", json={
        "country_risk": "standard",
        "risks": [{"criterion": c[0], "level": "low", "note": "Checked against the records."} for c in CRITERIA],
        "mitigation": [{"action": "Walked every boundary with GPS", "done": True}],
        "conclusion": conclusion,
        "summary": "All plots mapped and screened low risk; volumes reconcile; land documents on file.",
    })
    assert r.status_code == 201, r.text
    return r.json()


def test_declaring_freezes_the_evidence_and_locks_the_shipment(client, agent_id, fake_screening):
    ids = _ready(client, agent_id)
    sid = ids["shipment_id"]
    r = client.post(f"/api/v1/shipments/{sid}/declare")
    assert r.status_code == 201, r.text
    assert r.json()["version"] == 1

    shipment = client.get(f"/api/v1/shipments/{sid}").json()
    assert shipment["status"] == "declared"

    # locked: no edits, no batch changes, no waivers
    assert client.patch(f"/api/v1/shipments/{sid}", json={"buyer_name": "Other BV"}).status_code == 409
    assert client.patch(f"/api/v1/shipments/{sid}", json={"remove_batch_ids": [ids["batch_id"]]}).status_code == 409
    assert client.post(f"/api/v1/shipments/{sid}/declare").status_code == 409

    # the frozen copy doesn't move when the underlying data changes later
    frozen = client.get(f"/api/v1/shipments/{sid}/evidence-pack").json()
    assert frozen["declaration"]["version"] == 1
    client.patch(f"/api/v1/farmers/{ids['farmer_id']}", json={"full_name": "Renamed Farmer"})
    again = client.get(f"/api/v1/shipments/{sid}/evidence-pack").json()
    assert again["content_sha256"] == frozen["content_sha256"]
    live = client.get(f"/api/v1/shipments/{sid}/evidence-pack", params={"live": "true"}).json()
    assert live["content_sha256"] != frozen["content_sha256"]
    assert client.get(f"/api/v1/shipments/{sid}/geolocation.geojson").status_code == 200


def test_traces_numbers_and_withdraw_to_amend(client, agent_id, fake_screening):
    sid = _ready(client, agent_id)["shipment_id"]
    client.post(f"/api/v1/shipments/{sid}/declare")
    r = client.patch(f"/api/v1/shipments/{sid}/declaration",
                     json={"dds_reference": "25NLXXXXXX1234", "dds_verification_number": "AB12CD34"})
    assert r.status_code == 200 and r.json()["dds_reference"] == "25NLXXXXXX1234"
    assert client.get(f"/api/v1/shipments/{sid}").json()["dds_reference"] == "25NLXXXXXX1234"

    w = client.post(f"/api/v1/shipments/{sid}/declaration/withdraw", json={"reason": "Buyer asked to change the batch list"})
    assert w.status_code == 200 and w.json()["withdrawn_at"]
    assert client.get(f"/api/v1/shipments/{sid}").json()["status"] == "draft"
    assert client.patch(f"/api/v1/shipments/{sid}", json={"buyer_name": "New Buyer BV"}).status_code == 200

    r2 = client.post(f"/api/v1/shipments/{sid}/declare")
    assert r2.status_code == 201 and r2.json()["version"] == 2
    history = client.get(f"/api/v1/shipments/{sid}/declarations").json()
    assert [d["version"] for d in history] == [2, 1] and history[1]["withdrawn_reason"]

    actions = [e["action"] for e in client.get("/api/v1/audit", params={"entity_id": sid}).json()]
    for a in ("shipment.declared", "shipment.declaration_updated", "shipment.declaration_withdrawn"):
        assert a in actions, a


def test_database_refuses_to_change_or_delete_a_declaration(client, agent_id, fake_screening, db):
    sid = _ready(client, agent_id)["shipment_id"]
    client.post(f"/api/v1/shipments/{sid}/declare")
    with pytest.raises(Exception):
        db.execute(text("UPDATE shipment_declarations SET readiness_score = 1 WHERE shipment_id = :s"), {"s": sid})
        db.commit()
    db.rollback()
    with pytest.raises(Exception):
        db.execute(text("DELETE FROM shipment_declarations WHERE shipment_id = :s"), {"s": sid})
        db.commit()
    db.rollback()


def test_a_blocked_shipment_cannot_be_declared(client, agent_id):
    ids = _clean_chain(client, agent_id)  # never screened, no export certificate
    r = client.post(f"/api/v1/shipments/{ids['shipment_id']}/declare")
    assert r.status_code == 422
    assert client.get(f"/api/v1/shipments/{ids['shipment_id']}").json()["status"] == "draft"


def test_waiver_lifts_a_finding_and_is_recorded(client, agent_id, fake_screening):
    ids = _clean_chain(client, agent_id)
    sid = ids["shipment_id"]
    _screen(client, sid)
    first = client.post(f"/api/v1/shipments/{sid}/assess").json()
    cert = next(f for f in first["findings"] if f["rule_id"] == "document.missing_required_shipment_document")
    assert first["is_blocked"] is True and cert["waivable"] is True

    assert client.post(f"/api/v1/shipments/{sid}/waivers",
                       json={"rule_id": cert["rule_id"], "entity_id": cert["entity_id"], "reason": "too short"}).status_code == 422
    w = client.post(f"/api/v1/shipments/{sid}/waivers", json={
        "rule_id": cert["rule_id"], "entity_id": cert["entity_id"],
        "reason": "Buyer collects the export certificate directly from NEPC at the port of Lagos."})
    assert w.status_code == 201, w.text

    second = client.post(f"/api/v1/shipments/{sid}/assess").json()
    waived = next(f for f in second["findings"] if f["rule_id"] == cert["rule_id"])
    assert waived["status"] == "waived" and "NEPC" in waived["waiver_reason"]
    assert second["is_blocked"] is False and second["score"] == 100
    assert client.get(f"/api/v1/shipments/{sid}/readiness").json()["findings"][0]["status"] == "waived"

    client.post(f"/api/v1/shipments/{sid}/waivers/{w.json()['id']}/revoke")
    third = client.post(f"/api/v1/shipments/{sid}/assess").json()
    assert third["is_blocked"] is True

    actions = [e["action"] for e in client.get("/api/v1/audit", params={"entity_id": sid}).json()]
    assert "finding.waived" in actions and "finding.waiver_revoked" in actions


def test_core_eudr_checks_cannot_be_waived(client, agent_id):
    ids = _clean_chain(client, agent_id)  # not screened
    sid = ids["shipment_id"]
    result = client.post(f"/api/v1/shipments/{sid}/assess").json()
    defo = next(f for f in result["findings"] if f["rule_id"] == "farm.deforestation_risk")
    assert defo["waivable"] is False
    r = client.post(f"/api/v1/shipments/{sid}/waivers", json={
        "rule_id": defo["rule_id"], "entity_id": defo["entity_id"], "reason": "We know this farm is fine, trust us."})
    assert r.status_code == 422


def test_only_reviewers_and_admins_can_waive_or_declare(client, agent_id, anon):
    staff_email = f"staff{uuid.uuid4().hex[:6]}@coop.ng"
    client.post("/api/v1/users", json={"name": "Staff", "email": staff_email, "role": "exporter_staff",
                                        "password": "staff-password-77"})
    token = anon.post("/api/v1/auth/login", json={"email": staff_email, "password": "staff-password-77"}).json()["access_token"]
    sid = _clean_chain(client, agent_id)["shipment_id"]
    client.post(f"/api/v1/shipments/{sid}/assess")
    h = {"Authorization": f"Bearer {token}"}
    assert anon.post(f"/api/v1/shipments/{sid}/declare", headers=h).status_code == 403
    assert anon.post(f"/api/v1/shipments/{sid}/waivers", headers=h, json={
        "rule_id": "shipment.missing_buyer", "entity_id": sid, "reason": "x" * 30}).status_code == 403


def test_legality_rule_flags_farmers_without_land_documents(client, agent_id):
    ids = _clean_chain(client, agent_id)
    farmer = client.post("/api/v1/farmers", json={"full_name": "No Papers", "national_id_number": "N9", "phone_number": "+234"}).json()["id"]
    ring = [[5.3100, 7.3100], [5.3120, 7.3100], [5.3120, 7.3120], [5.3100, 7.3120]]
    farm = client.post("/api/v1/farms", json={"farmer_id": farmer, "polygon_ring": ring}).json()["id"]
    client.post("/api/v1/harvests", json={"farm_id": farm, "harvest_date": "2026-06-01", "quantity_kg": 300})
    ce = client.post("/api/v1/collection-events", json={"farm_id": farm, "agent_user_id": agent_id,
                                                        "weight_kg": 100, "location_recorded": True}).json()["id"]
    batch = client.post("/api/v1/batches", json={"output_kg": 100, "inputs": [{"collection_event_id": ce, "quantity_kg": 100}]}).json()["id"]
    client.patch(f"/api/v1/shipments/{ids['shipment_id']}", json={"add_batch_ids": [batch]})
    findings = client.post(f"/api/v1/shipments/{ids['shipment_id']}/assess").json()["findings"]
    flagged = {f["entity_id"] for f in findings if f["rule_id"] == "farmer.missing_land_tenure"}
    assert flagged == {farmer}  # the first farmer has a land document, this one doesn't
