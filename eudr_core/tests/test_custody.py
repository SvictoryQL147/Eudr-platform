"""Batch splits, merges, processing loss and custody transfers (master
prompt Phase 2). Needs Postgres+PostGIS."""
import uuid
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.database import engine
from app.main import app
from tests.test_dds_statements import _plot
from tests.test_real_database_integration import (  # noqa: F401  (fixtures)
    agent_id,
    anon,
    client,
    fake_screening,
    pytestmark,
    session,
)

CSRF = {"X-Requested-With": "ala"}
PASSWORD = "custody-test-pass-2026"


def _batch(c, agent_id, weight=1000, label=None):
    """A batch from one collection on its own plot."""
    _plot["n"] += 1
    d = 0.01 * _plot["n"]
    farmer = c.post("/api/v1/farmers", json={
        "full_name": f"Custody Farmer {_plot['n']}", "phone_number": "+2348011111111",
        "national_id_number": f"NIN{uuid.uuid4().hex[:9].upper()}", "community": "Idanre", "state": "Ondo"}).json()["id"]
    ring = [[5.11 + d, 7.11], [5.112 + d, 7.11], [5.112 + d, 7.112], [5.11 + d, 7.112]]
    farm = c.post("/api/v1/farms", json={"farmer_id": farmer, "name": "Plot", "polygon_ring": ring}).json()["id"]
    c.post("/api/v1/harvests", json={"farm_id": farm, "harvest_date": "2026-06-01", "quantity_kg": weight + 50})
    ce = c.post("/api/v1/collection-events", json={"farm_id": farm, "agent_user_id": agent_id, "weight_kg": weight,
                                                   "location_recorded": True}).json()["id"]
    r = c.post("/api/v1/batches", json={"output_kg": weight, "label": label,
                                        "inputs": [{"collection_event_id": ce, "quantity_kg": weight}]})
    assert r.status_code == 201, r.text
    return r.json()["id"], ce, farm


def _batches(c):
    return {b["id"]: b for b in c.get("/api/v1/batches").json()}


def _org(name):
    c = TestClient(app, headers=CSRF)
    email = f"cus-{uuid.uuid4().hex[:10]}@alatrace.test"
    r = c.post("/api/v1/auth/register", json={"organization_name": name, "name": f"Admin of {name}",
                                              "email": email, "password": PASSWORD})
    assert r.status_code == 201, r.text
    return {"c": c, "email": email, "org": r.json()["organization"]["id"], "name": name}


def _connect(supplier, buyer):
    r = supplier.post("/api/v1/relationships", json={"email": buyer["email"], "their_side": "buyer",
                                                      "commodities": ["cocoa"]})
    token = parse_qs(urlparse(r.json()["invite_url"]).query)["token"][0]
    assert buyer["c"].post("/api/v1/relationships/accept", json={"token": token}).status_code == 200


def _history(c, action):
    body = c.get("/api/v1/audit", params={"action": action}).json()
    items = body["items"] if isinstance(body, dict) else body
    return [e for e in items if e["action"] == action]


# --- Transformations ----------------------------------------------------------------


def test_split_keeps_mass_balance_and_traceability(client, agent_id):
    bid, ce, farm = _batch(client, agent_id, 1000, "LOT-A")
    r = client.post("/api/v1/batches/transform", json={
        "kind": "split", "input_batch_ids": [bid], "loss_kg": 20,
        "outputs": [{"output_kg": 600, "label": "LOT-A1"}, {"output_kg": 380, "label": "LOT-A2"}]})
    assert r.status_code == 201, r.text
    t = r.json()
    assert (t["input_kg"], t["output_kg"], t["loss_kg"], t["loss_percent"]) == (1000, 980, 20, 2.0)
    kids = [o["id"] for o in t["outputs"]]

    rows = _batches(client)
    assert rows[bid]["status"] == "consumed"
    for k, kg in zip(kids, (600, 380)):
        assert rows[k]["status"] == "open" and rows[k]["origin"] == "transformation"
        # Each output traces back to the same farm, with kilos summing to its weight.
        assert rows[k]["input_total_kg"] == kg and rows[k]["inputs"][0]["farm_id"] == farm

    # The consumed parent can't ship, be split again or be transferred.
    s = client.post("/api/v1/shipments", json={"reference": "X", "batch_ids": [bid]})
    assert s.status_code == 422 and "ship those instead" in s.text
    assert client.post("/api/v1/batches/transform", json={"kind": "process", "input_batch_ids": [bid],
                                                           "outputs": [{"output_kg": 900}], "loss_kg": 100}).status_code == 422

    # Derived kilos never free up or double-count the collection.
    more = client.post("/api/v1/batches", json={"output_kg": 1, "inputs": [{"collection_event_id": ce, "quantity_kg": 1}]})
    assert more.status_code == 422 and "0.0 kg left" in more.text

    lineage = client.get(f"/api/v1/batches/{kids[0]}/lineage").json()
    assert lineage["made_by"]["kind"] == "split" and lineage["made_by"]["inputs"][0]["id"] == bid
    assert client.get(f"/api/v1/batches/{bid}/lineage").json()["used_in"]["id"] == t["id"]
    assert _history(client, "batch.split")


def test_weights_must_balance(client, agent_id):
    bid, _, _ = _batch(client, agent_id, 500)
    for body, snippet in (
        ({"kind": "process", "input_batch_ids": [bid], "outputs": [{"output_kg": 520}]}, "don't balance"),  # phantom gain
        ({"kind": "process", "input_batch_ids": [bid], "outputs": [{"output_kg": 450}], "loss_kg": 10}, "don't balance"),
        ({"kind": "split", "input_batch_ids": [bid], "outputs": [{"output_kg": 500}]}, "two or more"),
        ({"kind": "merge", "input_batch_ids": [bid], "outputs": [{"output_kg": 500}]}, "two or more batches"),
        ({"kind": "process", "input_batch_ids": [bid, bid], "outputs": [{"output_kg": 500}]}, "listed twice"),
    ):
        r = client.post("/api/v1/batches/transform", json=body)
        assert r.status_code == 422 and snippet in r.text, (body, r.text)
    neg = client.post("/api/v1/batches/transform", json={"kind": "process", "input_batch_ids": [bid],
                                                          "outputs": [{"output_kg": 510}], "loss_kg": -10})
    assert neg.status_code == 422
    assert _batches(client)[bid]["status"] == "open"  # nothing was consumed


def test_merge_and_process_then_ship(client, agent_id, fake_screening):
    a, _, farm_a = _batch(client, agent_id, 300)
    b, _, farm_b = _batch(client, agent_id, 200)
    m = client.post("/api/v1/batches/transform", json={"kind": "merge", "input_batch_ids": [a, b],
                                                        "outputs": [{"output_kg": 500, "label": "MIX"}]})
    assert m.status_code == 201, m.text
    merged = m.json()["outputs"][0]["id"]
    p = client.post("/api/v1/batches/transform", json={"kind": "process", "input_batch_ids": [merged],
                                                        "outputs": [{"output_kg": 440, "label": "DRIED"}], "loss_kg": 60,
                                                        "note": "Sun-dried 6 days"})
    assert p.status_code == 201, p.text
    dried = p.json()["outputs"][0]["id"]
    row = _batches(client)[dried]
    assert {i["farm_id"] for i in row["inputs"]} == {farm_a, farm_b}
    assert row["input_total_kg"] == 440
    share = {i["farm_id"]: i["quantity_kg"] for i in row["inputs"]}
    assert share == {farm_a: 264.0, farm_b: 176.0}  # 300:200 of the 440 kg left

    sid = client.post("/api/v1/shipments", json={"reference": f"DRY-{uuid.uuid4().hex[:4]}", "destination_country": "Netherlands",
                                                 "buyer_name": "ACME BV", "batch_ids": [dried]}).json()["id"]
    findings = client.post(f"/api/v1/shipments/{sid}/assess").json()
    rule_ids = {f["rule_id"] for f in findings.get("findings", [])}
    assert "batch.quantity_mismatch" not in rule_ids and "batch.missing_inputs" not in rule_ids
    geo = client.get(f"/api/v1/shipments/{sid}/geolocation.geojson").json()
    assert len(geo["features"]) == 2
    # In a shipment now: it can't be split any more.
    r = client.post("/api/v1/batches/transform", json={"kind": "split", "input_batch_ids": [dried],
                                                        "outputs": [{"output_kg": 220}, {"output_kg": 220}]})
    assert r.status_code == 422 and "in a shipment" in r.text


def test_records_cannot_be_deleted(client, agent_id):
    bid, _, _ = _batch(client, agent_id, 100)
    t = client.post("/api/v1/batches/transform", json={"kind": "process", "input_batch_ids": [bid],
                                                        "outputs": [{"output_kg": 90}], "loss_kg": 10}).json()
    for table, col, val in (("batch_transformations", "id", t["id"]), ("batch_lineage", "transformation_id", t["id"])):
        with pytest.raises(Exception):
            with engine.begin() as conn:
                conn.execute(text(f"DELETE FROM {table} WHERE {col} = :v"), {"v": val})


# --- Custody transfers ----------------------------------------------------------------


@pytest.fixture()
def coop_and_exporter(session, agent_id):
    coop, data = session
    exporter = _org(f"Lagos Exporter {uuid.uuid4().hex[:6]}")
    _connect(coop, exporter)
    return coop, exporter


def test_handover_accepted_with_transit_loss(coop_and_exporter, agent_id, fake_screening):
    coop, exp = coop_and_exporter
    bid, _, farm = _batch(coop, agent_id, 800, "COOP-7")
    r = coop.post(f"/api/v1/batches/{bid}/transfer", json={"to_organization_id": exp["org"], "note": "Truck LAG-123"})
    assert r.status_code == 201, r.text
    x = r.json()
    assert x["status"] == "proposed" and x["sent_kg"] == 800 and x["direction"] == "outgoing"
    # Locked while proposed.
    assert _batches(coop)[bid]["status"] == "in_transfer"
    assert coop.post("/api/v1/shipments", json={"reference": "Y", "batch_ids": [bid]}).status_code == 422

    incoming = exp["c"].get("/api/v1/transfers", params={"direction": "incoming"}).json()
    assert [i["id"] for i in incoming] == [x["id"]] and incoming[0]["partner"]["name"]
    # Receiving more than was sent is refused.
    assert exp["c"].post(f"/api/v1/transfers/{x['id']}/accept", json={"received_kg": 805}).status_code == 422
    r = exp["c"].post(f"/api/v1/transfers/{x['id']}/accept", json={"received_kg": 790, "note": "Sacks damp"})
    assert r.status_code == 200, r.text
    got = r.json()
    assert got["status"] == "accepted" and got["received_kg"] == 790
    new_id = got["received_batch_id"]
    assert new_id != bid

    # The exporter now owns a 790 kg batch that traces to the coop's farm.
    mine = _batches(exp["c"])
    assert new_id in mine and mine[new_id]["output_kg"] == 790 and mine[new_id]["origin"] == "transfer"
    assert mine[new_id]["inputs"][0]["farm_id"] == farm
    assert bid not in _batches(coop)  # no longer the coop's
    lineage = exp["c"].get(f"/api/v1/batches/{new_id}/lineage").json()
    assert lineage["made_by"]["kind"] == "transit_loss" and lineage["made_by"]["loss_kg"] == 10
    # The coop can still follow what happened to the batch it sent.
    sent = coop.get(f"/api/v1/batches/{bid}/lineage").json()
    assert sent["transfers"][0]["status"] == "accepted" and sent["transfers"][0]["received_kg"] == 790
    assert any("10 kg short" in e["summary"] for e in _history(coop, "custody.accepted"))

    # The exporter can ship it and check it like its own.
    sid = exp["c"].post("/api/v1/shipments", json={"reference": "EXP-1", "destination_country": "Netherlands",
                                                    "buyer_name": "ACME BV", "batch_ids": [new_id]}).json()["id"]
    a = exp["c"].post(f"/api/v1/shipments/{sid}/assess")
    assert a.status_code == 201, a.text
    rule_ids = {f["rule_id"] for f in a.json().get("findings", [])}
    assert "batch.quantity_mismatch" not in rule_ids and "batch.missing_inputs" not in rule_ids
    assert len(exp["c"].get(f"/api/v1/shipments/{sid}/geolocation.geojson").json()["features"]) == 1
    # Deforestation screening runs on the coop's plot from the exporter's shipment.
    job = exp["c"].post("/api/v1/screening/jobs", json={"shipment_id": sid})
    assert job.status_code == 202, job.text
    assert exp["c"].get(f"/api/v1/screening/jobs/{job.json()['id']}").json()["status"] == "done"


def test_handover_exact_weight_keeps_the_batch(coop_and_exporter, agent_id):
    coop, exp = coop_and_exporter
    bid, _, _ = _batch(coop, agent_id, 300)
    x = coop.post(f"/api/v1/batches/{bid}/transfer", json={"to_organization_id": exp["org"]}).json()
    got = exp["c"].post(f"/api/v1/transfers/{x['id']}/accept", json={"received_kg": 300}).json()
    assert got["received_batch_id"] == bid
    assert _batches(exp["c"])[bid]["status"] == "open"


def test_reject_and_cancel_unlock_the_batch(coop_and_exporter, agent_id):
    coop, exp = coop_and_exporter
    bid, _, _ = _batch(coop, agent_id, 200)
    x = coop.post(f"/api/v1/batches/{bid}/transfer", json={"to_organization_id": exp["org"]}).json()
    # Only one open offer per batch.
    assert coop.post(f"/api/v1/batches/{bid}/transfer", json={"to_organization_id": exp["org"]}).status_code == 422
    r = exp["c"].post(f"/api/v1/transfers/{x['id']}/reject", json={"note": "Moisture too high"})
    assert r.status_code == 200 and r.json()["status"] == "rejected"
    assert _batches(coop)[bid]["status"] == "open"
    assert any("Moisture too high" in e["summary"] for e in _history(coop, "custody.rejected"))
    assert exp["c"].post(f"/api/v1/transfers/{x['id']}/accept", json={"received_kg": 200}).status_code == 409

    y = coop.post(f"/api/v1/batches/{bid}/transfer", json={"to_organization_id": exp["org"]}).json()
    assert coop.post(f"/api/v1/transfers/{y['id']}/cancel").json()["status"] == "cancelled"
    assert _batches(coop)[bid]["status"] == "open"
    assert exp["c"].post(f"/api/v1/transfers/{y['id']}/accept", json={"received_kg": 200}).status_code == 409


def test_who_can_do_what(coop_and_exporter, agent_id):
    coop, exp = coop_and_exporter
    bid, _, _ = _batch(coop, agent_id, 150)
    outsider = _org(f"Outsider {uuid.uuid4().hex[:6]}")
    # Only to a connected buyer.
    assert coop.post(f"/api/v1/batches/{bid}/transfer", json={"to_organization_id": outsider["org"]}).status_code == 404
    # The buyer can't hand the supplier's batch to itself, and nobody else can touch it.
    assert exp["c"].post(f"/api/v1/batches/{bid}/transfer", json={"to_organization_id": exp["org"]}).status_code == 404
    assert outsider["c"].get(f"/api/v1/batches/{bid}/lineage").status_code == 404
    x = coop.post(f"/api/v1/batches/{bid}/transfer", json={"to_organization_id": exp["org"]}).json()
    # Only the receiver answers; only the sender cancels.
    assert coop.post(f"/api/v1/transfers/{x['id']}/accept", json={"received_kg": 150}).status_code == 404
    assert outsider["c"].post(f"/api/v1/transfers/{x['id']}/accept", json={"received_kg": 150}).status_code == 404
    assert exp["c"].post(f"/api/v1/transfers/{x['id']}/cancel").status_code == 404
    assert outsider["c"].get("/api/v1/transfers").json() == []
    # Before accepting, the exporter can't open the batch itself.
    assert exp["c"].get(f"/api/v1/batches/{bid}").status_code == 404

    # Ending the link blocks accepting a pending handover.
    rel = next(r for r in exp["c"].get("/api/v1/relationships").json() if r["status"] == "active")
    exp["c"].post(f"/api/v1/relationships/{rel['id']}/end", json={"reason": "Stopped buying"})
    assert exp["c"].post(f"/api/v1/transfers/{x['id']}/accept", json={"received_kg": 150}).status_code == 409
    assert coop.post(f"/api/v1/transfers/{x['id']}/cancel").status_code == 200


def test_transfers_cannot_be_deleted(coop_and_exporter, agent_id):
    coop, exp = coop_and_exporter
    bid, _, _ = _batch(coop, agent_id, 120)
    x = coop.post(f"/api/v1/batches/{bid}/transfer", json={"to_organization_id": exp["org"]}).json()
    with pytest.raises(Exception):
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM custody_transfers WHERE id = :v"), {"v": x["id"]})
