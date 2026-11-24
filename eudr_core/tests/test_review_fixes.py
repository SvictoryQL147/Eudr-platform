"""
Regression tests for the November 2026 review fixes:

1. Demo screening results no longer count as real.
2. A farm's harvest can't be collected and sold again in another shipment.
3. Duplicate plots are caught against the whole organization, and a small
   plot drawn inside a big one is flagged.
4. Documents can't point at files the server stores for someone else.
5. A password reset unlocks a locked account.
6. A batch can only be in one shipment, enforced by the database.

The rule tests run without a database; the API tests need Postgres+PostGIS
and are skipped without one, like the other integration tests.
"""
import uuid
from dataclasses import replace

import pytest
from sqlalchemy import text

from app.config import Settings, get_settings
from app.database import engine
from app.services.rules import collection_rules, deforestation_rules, farm_rules
from tests.fixtures import clean_context, clean_farm


def _settings(**kw) -> Settings:
    return Settings(**kw)


# --- 1. Demo screening ---------------------------------------------------------


def _demo_ctx(risk="low"):
    ctx = clean_context()
    ctx.farms["farm-1"] = replace(ctx.farms["farm-1"], deforestation_risk=risk, screening_provider="demo")
    return ctx


def test_demo_low_result_counts_as_not_screened_when_real_screening_is_on():
    for provider in ("whisp", "none"):
        [f] = deforestation_rules.deforestation_risk(_demo_ctx("low"), _settings(screening_provider=provider))
        assert f.rule_id == "farm.deforestation_risk" and f.severity == "medium"
        assert "DEMO" in f.message


def test_demo_result_in_demo_mode_is_flagged_as_demo():
    findings = deforestation_rules.deforestation_risk(_demo_ctx("low"), _settings(screening_provider="demo"))
    assert [f.rule_id for f in findings] == ["farm.deforestation_demo_result"]


def test_real_low_result_still_passes():
    assert deforestation_rules.deforestation_risk(clean_context(), _settings(screening_provider="whisp")) == []


# --- 2. Harvest sold twice -------------------------------------------------------


def test_collections_in_other_shipments_count_against_the_harvest():
    ctx = clean_context()  # 500 kg harvested, 480 kg collected in this shipment
    ctx.farms["farm-1"] = replace(ctx.farms["farm-1"], org_collected_kg=960)  # 480 more sold elsewhere
    [f] = collection_rules.collection_weight_exceeds_harvest(ctx, _settings())
    assert f.severity == "critical" and "960.0 kg collected in total" in f.message


def test_unknown_org_total_falls_back_to_this_shipment():
    ctx = clean_context()
    assert ctx.farms["farm-1"].org_collected_kg is None
    assert collection_rules.collection_weight_exceeds_harvest(ctx, _settings()) == []


# --- 3. Duplicate plots -----------------------------------------------------------


def _square(lat, lon, size):
    return [(lat, lon), (lat + size, lon), (lat + size, lon + size), (lat, lon + size)]


def test_small_plot_inside_big_plot_is_flagged():
    ctx = clean_context()
    big = replace(clean_farm("big"), polygon_coords=_square(6.5, 3.3, 0.0284))  # ~10 ha
    small = replace(clean_farm("small"), polygon_coords=_square(6.5, 3.3, 0.009))  # ~1 ha inside it
    ctx.farms = {"big": big, "small": small}
    findings = farm_rules.duplicate_farm_geometry(ctx, _settings())
    assert {f.entity_id for f in findings} == {"big", "small"}


def test_duplicate_outside_the_shipment_is_flagged():
    ctx = clean_context()
    copy = replace(clean_farm("copy-elsewhere"), polygon_coords=ctx.farms["farm-1"].polygon_coords)
    ctx.neighbour_farms = {"copy-elsewhere": copy}
    [f] = farm_rules.duplicate_farm_geometry(ctx, _settings())
    assert f.entity_id == "farm-1" and "not in this shipment" in f.message


def test_plots_that_only_share_an_edge_are_not_duplicates():
    ctx = clean_context()
    a = replace(clean_farm("a"), polygon_coords=_square(6.5, 3.3, 0.001))
    b = replace(clean_farm("b"), polygon_coords=_square(6.5, 3.301, 0.001))  # touches a's edge
    ctx.farms = {"a": a, "b": b}
    assert farm_rules.duplicate_farm_geometry(ctx, _settings()) == []


# --- API tests (need Postgres + PostGIS) --------------------------------------------


def _db_ok():
    try:
        with engine.connect() as c:
            c.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


needs_db = pytest.mark.skipif(not _db_ok(), reason="No reachable Postgres+PostGIS")
PW = "correct-horse-battery-1"


@pytest.fixture
def client(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import app

    monkeypatch.setattr(get_settings(), "storage_dir", str(tmp_path))
    c = TestClient(app)
    email = f"{uuid.uuid4().hex[:10]}@test.ng"
    r = c.post("/api/v1/auth/register", json={"organization_name": "Review Org", "name": "Rev Admin",
                                               "email": email, "password": PW})
    assert r.status_code == 201, r.text
    c.headers.update({"Authorization": f"Bearer {r.json()['access_token']}"})
    c.email = email
    return c


def _chain(c, ring=None, harvest=500, weight=480):
    farmer = c.post("/api/v1/farmers", json={"full_name": "F One", "national_id_number": "N1",
                                              "phone_number": "+234"}).json()["id"]
    ring = ring or [[5.11, 7.11], [5.112, 7.11], [5.112, 7.112], [5.11, 7.112]]
    farm = c.post("/api/v1/farms", json={"farmer_id": farmer, "polygon_ring": ring}).json()["id"]
    if harvest:
        c.post("/api/v1/harvests", json={"farm_id": farm, "harvest_date": "2026-06-01", "quantity_kg": harvest})
    return farm


def _ship(c, farm, weight):
    ce = c.post("/api/v1/collection-events", json={"farm_id": farm, "weight_kg": weight}).json()["id"]
    batch = c.post("/api/v1/batches", json={"output_kg": weight,
                                             "inputs": [{"collection_event_id": ce, "quantity_kg": weight}]}).json()["id"]
    return c.post("/api/v1/shipments", json={"batch_ids": [batch]}).json()["id"], batch


@needs_db
def test_second_shipment_from_the_same_harvest_is_blocked(client):
    farm = _chain(client)
    first, _ = _ship(client, farm, 480)
    rule_ids = {f["rule_id"] for f in client.post(f"/api/v1/shipments/{first}/assess").json()["findings"]}
    assert "collection.weight_exceeds_harvest" not in rule_ids
    second, _ = _ship(client, farm, 480)  # the same 500 kg harvest, sold again
    rule_ids = {f["rule_id"] for f in client.post(f"/api/v1/shipments/{second}/assess").json()["findings"]}
    assert "collection.weight_exceeds_harvest" in rule_ids


@needs_db
def test_duplicate_plot_outside_the_shipment_is_found_with_postgis(client):
    ring = [[5.21, 7.21], [5.212, 7.21], [5.212, 7.212], [5.21, 7.212]]
    farm = _chain(client, ring=ring)
    _chain(client, ring=ring)  # same plot registered again, never shipped
    shipment, _ = _ship(client, farm, 480)
    findings = client.post(f"/api/v1/shipments/{shipment}/assess").json()["findings"]
    assert any(f["rule_id"] == "farm.duplicate_farm_geometry" and f["entity_id"] == farm for f in findings)


@needs_db
def test_document_cannot_point_at_a_stored_file(client):
    farm = _chain(client)
    shipment, _ = _ship(client, farm, 100)
    for key in ("s3:other-org/abc.pdf", "local:other-org/abc.pdf", "S3:x"):
        r = client.post("/api/v1/documents", json={"document_type": "export_certificate", "linked_to_type": "shipment",
                                                   "linked_to_id": shipment, "object_key": key})
        assert r.status_code == 422, key


@needs_db
def test_download_refuses_a_key_outside_the_organization(client):
    from app.database import SessionLocal
    from app.models import core as m

    farm = _chain(client)
    shipment, _ = _ship(client, farm, 100)
    r = client.post("/api/v1/documents", json={"document_type": "other", "linked_to_type": "shipment",
                                               "linked_to_id": shipment, "object_key": "external/ref.pdf"})
    doc_id = r.json()["id"]
    with SessionLocal() as db:  # simulate a row that points at another org's stored file
        db.info["audit_disabled"] = True
        db.get(m.Document, doc_id).object_key = f"local:{uuid.uuid4()}/secret.pdf"
        db.commit()
    assert client.get(f"/api/v1/documents/{doc_id}/file").status_code == 404
    assert client.get(f"/api/v1/documents/{doc_id}/link").status_code == 404


@needs_db
def test_password_reset_unlocks_a_locked_account(client):
    import re

    from fastapi.testclient import TestClient

    from app.main import app
    from app.services import email as email_service

    c = TestClient(app)
    s = get_settings()
    for _ in range(s.login_max_failures):
        c.post("/api/v1/auth/login", json={"email": client.email, "password": "nope-nope-nope"})
    assert c.post("/api/v1/auth/login", json={"email": client.email, "password": PW}).status_code == 429
    email_service.OUTBOX.clear()
    c.post("/api/v1/auth/forgot-password", json={"email": client.email})
    token = re.search(r"token=([\w-]+)", email_service.OUTBOX[-1]["text"]).group(1)
    assert c.post("/api/v1/auth/reset-password", json={"token": token, "password": "brand-new-password-9"}).status_code == 200
    assert c.post("/api/v1/auth/login", json={"email": client.email, "password": "brand-new-password-9"}).status_code == 200


@needs_db
def test_database_refuses_a_batch_in_two_shipments(client):
    from sqlalchemy.exc import IntegrityError

    from app.database import SessionLocal
    from app.models import core as m

    farm = _chain(client)
    shipment, batch = _ship(client, farm, 100)
    other = client.post("/api/v1/shipments", json={}).json()["id"]
    with SessionLocal() as db, pytest.raises(IntegrityError):
        db.info["audit_disabled"] = True
        db.add(m.ShipmentBatch(shipment_id=other, batch_id=batch))
        db.commit()


# --- Security pass (24 Nov) -----------------------------------------------------------


@needs_db
def test_login_works_for_an_account_stored_with_capitals(client):
    from fastapi.testclient import TestClient

    from app.database import SessionLocal
    from app.main import app
    from app.models import core as m

    with SessionLocal() as db:  # an account added outside the API, e.g. by a seed script
        db.info["audit_disabled"] = True
        user = db.query(m.User).filter(m.User.email == client.email).one()
        user.email = client.email.replace(client.email[0], client.email[0].upper(), 1).upper()
        db.commit()
    c = TestClient(app)
    assert c.post("/api/v1/auth/login", json={"email": client.email, "password": PW}).status_code == 200


@needs_db
def test_field_agents_see_only_the_last_four_digits_of_national_ids(client):
    from fastapi.testclient import TestClient

    from app.main import app

    farmer = client.post("/api/v1/farmers", json={"full_name": "Ada Obi", "national_id_number": "12345678901"}).json()
    assert farmer["national_id_number"] == "12345678901"  # admin sees it in full
    agent_email = f"agent{uuid.uuid4().hex[:6]}@test.ng"
    r = client.post("/api/v1/users", json={"name": "Field Agent", "email": agent_email,
                                                 "role": "field_agent", "password": "agent-password-77"})
    assert r.status_code in (200, 201), r.text
    agent = TestClient(app)
    token = agent.post("/api/v1/auth/login", json={"email": agent_email, "password": "agent-password-77"}).json()["access_token"]
    agent.headers.update({"Authorization": f"Bearer {token}"})
    seen = agent.get(f"/api/v1/farmers/{farmer['id']}").json()["national_id_number"]
    assert seen.endswith("8901") and "1234567" not in seen
    # an edit form sending the masked value back must not overwrite the real number
    agent.patch(f"/api/v1/farmers/{farmer['id']}", json={"national_id_number": seen, "community": "Ondo"})
    assert client.get(f"/api/v1/farmers/{farmer['id']}").json()["national_id_number"] == "12345678901"


@needs_db
def test_adding_and_removing_batches_is_in_the_audit_log(client):
    farm = _chain(client)
    shipment, batch = _ship(client, farm, 100)
    client.patch(f"/api/v1/shipments/{shipment}", json={"remove_batch_ids": [batch]})
    actions = [e["action"] for e in client.get("/api/v1/audit", params={"entity_id": shipment}).json()]
    assert "shipment.batch_added" in actions and "shipment.batch_removed" in actions
    batch_actions = [e["action"] for e in client.get("/api/v1/audit", params={"entity_id": batch}).json()]
    assert "batch.input_added" in batch_actions


def test_forwarded_for_is_ignored_unless_behind_a_trusted_proxy(monkeypatch):
    from starlette.requests import Request

    from app.auth import client_ip

    scope = {"type": "http", "headers": [(b"x-forwarded-for", b"6.6.6.6")], "client": ("10.0.0.5", 1234)}
    monkeypatch.delenv("VERCEL", raising=False)
    monkeypatch.delenv("EUDR_TRUST_FORWARDED_FOR", raising=False)
    assert client_ip(Request(scope)) == "10.0.0.5"
    monkeypatch.setenv("VERCEL", "1")
    assert client_ip(Request(scope)) == "6.6.6.6"
