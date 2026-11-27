"""
Risk assessment records, the EU GeoJSON check on shipments, and buyer
share links. Needs Postgres+PostGIS like the other integration tests.
"""
import pytest
from sqlalchemy import text

from app.services.risk_assessment import CRITERIA
from tests.test_declarations_and_waivers import _ready, sign_risk_assessment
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


def _ready_without_risk(client, agent_id):
    ids = _clean_chain(client, agent_id)
    _screen(client, ids["shipment_id"])
    client.post("/api/v1/documents", json={"document_type": "export_certificate", "linked_to_type": "shipment",
                                           "linked_to_id": ids["shipment_id"], "object_key": "cert-ref-001"})
    return ids


def test_declaring_needs_a_negligible_risk_assessment(client, agent_id, fake_screening):
    sid = _ready_without_risk(client, agent_id)["shipment_id"]
    r = client.post(f"/api/v1/shipments/{sid}/declare")
    assert r.status_code == 422 and "risk assessment" in r.json()["detail"]

    sign_risk_assessment(client, sid, conclusion="not_negligible")
    assert client.post(f"/api/v1/shipments/{sid}/declare").status_code == 422

    second = sign_risk_assessment(client, sid)
    assert second["version"] == 2
    assert client.post(f"/api/v1/shipments/{sid}/declare").status_code == 201
    pack = client.get(f"/api/v1/shipments/{sid}/evidence-pack").json()
    assert pack["risk_assessment"]["version"] == 2 and pack["risk_assessment"]["conclusion"] == "negligible"
    assert pack["eu_geojson_check"]["passes"] is True
    # locked once declared
    assert client.post(f"/api/v1/shipments/{sid}/risk-assessments", json={}).status_code in (409, 422)
    actions = [e["action"] for e in client.get("/api/v1/audit", params={"entity_id": sid}).json()]
    assert "shipment.risk_assessed" in actions


def test_risk_assessment_rules(client, agent_id, fake_screening):
    sid = _ready_without_risk(client, agent_id)["shipment_id"]
    draft = client.get(f"/api/v1/shipments/{sid}/risk-assessment/draft").json()
    assert [c["criterion"] for c in draft["criteria"]] == [c[0] for c in CRITERIA]
    assert draft["facts"]["screened_plots"] == 1 and draft["facts"]["geojson_passes_eu_check"] is True
    deforestation = next(c for c in draft["criteria"] if c["criterion"] == "deforestation")
    assert deforestation["suggested_level"] == "low"

    base = {"country_risk": "standard", "mitigation": [], "conclusion": "negligible",
            "summary": "Reviewed every criterion against the records on file."}
    some = [{"criterion": "deforestation", "level": "low"}]
    r = client.post(f"/api/v1/shipments/{sid}/risk-assessments", json={**base, "risks": some})
    assert r.status_code == 422 and "every criterion" in r.json()["detail"]

    assert all(c["evidence"] or c["suggestion"] for c in draft["criteria"])  # something offered for every row
    high = [{"criterion": c[0], "level": "high" if c[0] == "mixing" else "low"} for c in CRITERIA]
    r = client.post(f"/api/v1/shipments/{sid}/risk-assessments", json={**base, "risks": high})
    assert r.status_code == 422 and "Write a finding for every criterion" in r.json()["detail"]
    for row in high:
        row["note"] = "One aggregator also buys from an unmapped village." if row["criterion"] == "mixing" else "Checked against the records."
    r = client.post(f"/api/v1/shipments/{sid}/risk-assessments", json={**base, "risks": high})
    assert r.status_code == 422 and "mitigation" in r.json()["detail"]
    r = client.post(f"/api/v1/shipments/{sid}/risk-assessments", json={
        **base, "risks": high, "mitigation": [{"action": "Re-weighed the batch at the warehouse", "done": True}]})
    assert r.status_code == 201


def test_database_refuses_to_change_a_risk_assessment(client, agent_id, fake_screening, db):
    sid = _ready_without_risk(client, agent_id)["shipment_id"]
    sign_risk_assessment(client, sid)
    with pytest.raises(Exception):
        db.execute(text("UPDATE shipment_risk_assessments SET conclusion = 'x' WHERE shipment_id = :s"), {"s": sid})
        db.commit()
    db.rollback()


def test_geolocation_check_and_eu_upload_file(client, agent_id, fake_screening):
    sid = _ready(client, agent_id)["shipment_id"]
    report = client.get(f"/api/v1/shipments/{sid}/geolocation/check").json()
    assert report["ok"] is True and report["feature_count"] == 1
    eu = client.get(f"/api/v1/shipments/{sid}/geolocation.geojson").json()
    assert set(eu["features"][0]["properties"]) <= {"ProducerName", "ProducerCountry", "ProductionPlace", "Area"}
    full = client.get(f"/api/v1/shipments/{sid}/geolocation.geojson", params={"format": "full"}).json()
    assert "FarmId" in full["features"][0]["properties"]


def test_buyer_share_link(client, agent_id, fake_screening, anon):
    sid = _ready(client, agent_id)["shipment_id"]
    assert client.post(f"/api/v1/shipments/{sid}/shares", json={"recipient_name": "Importer BV"}).status_code == 422
    client.post(f"/api/v1/shipments/{sid}/declare")
    r = client.post(f"/api/v1/shipments/{sid}/shares",
                    json={"recipient_name": "Importer BV", "recipient_email": "Ops@Importer.eu", "expires_in_days": 30})
    assert r.status_code == 201, r.text
    share = r.json()
    token = share["url"].rsplit("/share/", 1)[1]
    assert len(token) >= 40

    # the buyer: no account
    from fastapi.testclient import TestClient

    from app.main import app
    buyer = TestClient(app)
    view = buyer.get(f"/api/v1/public/shares/{token}")
    assert view.status_code == 200, view.text
    body = view.json()
    assert body["recipient_name"] == "Importer BV" and body["eu_geojson_check"]["ok"] is True
    assert "NIN000111222" not in view.text  # no national ID numbers
    assert view.headers["x-robots-tag"].startswith("noindex")
    assert body["evidence_pack"]["declaration"]["version"] == 1
    assert buyer.get(f"/api/v1/public/shares/{token}/geolocation.geojson").status_code == 200
    assert buyer.get("/api/v1/public/shares/not-a-real-token").status_code == 404

    sent = buyer.post(f"/api/v1/public/shares/{token}/reference",
                      json={"company": "Importer BV", "dds_reference": "26NLABCDEF1234", "dds_verification_number": "XY12"})
    assert sent.status_code == 200
    listed = client.get(f"/api/v1/shipments/{sid}/shares").json()
    assert listed[0]["buyer_dds_reference"] == "26NLABCDEF1234" and listed[0]["view_count"] == 1
    assert listed[0]["url"] is None  # the token is never shown again

    events = client.get("/api/v1/audit", params={"entity_id": sid}).json()
    actions = [e["action"] for e in events]
    assert "shipment.shared" in actions and "shipment.buyer_reference_received" in actions
    reply = next(e for e in events if e["action"] == "shipment.buyer_reference_received")
    assert reply["user_name"] == "Buyer (Importer BV)"

    # revoked, or the declaration withdrawn: the link stops working
    client.post(f"/api/v1/shipments/{sid}/shares/{share['id']}/revoke")
    assert buyer.get(f"/api/v1/public/shares/{token}").status_code == 404
    token2 = client.post(f"/api/v1/shipments/{sid}/shares", json={"recipient_name": "Other"}).json()["url"].rsplit("/", 1)[1]
    assert buyer.get(f"/api/v1/public/shares/{token2}").status_code == 200
    client.post(f"/api/v1/shipments/{sid}/declaration/withdraw", json={"reason": "Amending the batch list"})
    assert buyer.get(f"/api/v1/public/shares/{token2}").status_code == 404
