"""Farmer consent, data export and removal; bulk import of farmers and
plots; and the offline field kit's sync. Runs against the real database."""
import json
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.database import engine
from app.main import app
from tests.test_walkproof import PLOT, _walk


def _db_ok():
    try:
        with engine.connect() as c:
            c.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _db_ok(), reason="No reachable Postgres+PostGIS")
H = {"X-Requested-With": "ala"}

# ~110 m squares near Idanre, as GeoJSON [lon, lat]
def _sq(lon, lat, d=0.001):
    return [[lon, lat], [lon + d, lat], [lon + d, lat + d], [lon, lat + d], [lon, lat]]


def _admin():
    c = TestClient(app)
    email = f"{uuid.uuid4().hex[:10]}@ct.test"
    r = c.post("/api/v1/auth/register", json={"organization_name": "Consent Co", "name": "Ada Admin", "email": email,
                                              "password": "correct-horse-battery-1"})
    assert r.status_code == 201, r.text
    return c


# --- consent, export, removal ----------------------------------------------------

def test_consent_is_recorded_validated_and_withdrawn():
    c = _admin()
    r = c.post("/api/v1/farmers", json={"full_name": "Bisi Bello", "consent_method": "thumbprint"}, headers=H)
    assert r.status_code == 201, r.text
    f = r.json()
    assert f["consent_method"] == "thumbprint" and f["consent_given_at"] and f["consent_recorded_by_name"] == "Ada Admin"

    assert c.post("/api/v1/farmers", json={"full_name": "X Y", "consent_method": "nodded"}, headers=H).status_code == 422
    future = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
    r = c.post(f"/api/v1/farmers/{f['id']}/consent", json={"method": "signed_form", "given_at": future}, headers=H)
    assert r.status_code == 422

    r = c.post(f"/api/v1/farmers/{f['id']}/consent/withdraw", headers=H)
    assert r.status_code == 200 and r.json()["consent_withdrawn_at"]
    assert c.post(f"/api/v1/farmers/{f['id']}/consent/withdraw", headers=H).status_code == 409
    r = c.post(f"/api/v1/farmers/{f['id']}/consent", json={"method": "signed_form"}, headers=H)
    assert r.status_code == 200 and r.json()["consent_withdrawn_at"] is None


def test_export_then_remove_personal_details():
    c = _admin()
    f = c.post("/api/v1/farmers", json={"full_name": "Chidi Okeke", "phone_number": "08031234567",
                                         "national_id_number": "12345678901", "community": "Idanre",
                                         "consent_method": "signed_form"}, headers=H).json()
    c.post("/api/v1/farms", json={"farmer_id": f["id"], "name": "Back plot", "polygon_ring": _sq(5.1, 7.1)}, headers=H)

    r = c.get(f"/api/v1/farmers/{f['id']}/export")
    assert r.status_code == 200
    body = r.json()
    assert body["farmer"]["full_name"] == "Chidi Okeke" and body["farmer"]["national_id_number"] == "12345678901"
    assert body["farms"][0]["boundary"]["type"] == "Polygon"
    assert "attachment" in r.headers["content-disposition"]

    r = c.post(f"/api/v1/farmers/{f['id']}/anonymise", headers=H)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["full_name"].startswith("Removed farmer") and out["phone_number"] is None and out["national_id_number"] is None
    assert out["community"] == "Idanre" and out["anonymised_at"] and out["consent_withdrawn_at"]
    assert c.patch(f"/api/v1/farmers/{f['id']}", json={"full_name": "Chidi Again"}, headers=H).status_code == 409
    assert c.post(f"/api/v1/farmers/{f['id']}/anonymise", headers=H).status_code == 409

    with engine.connect() as conn:
        rows = conn.execute(text("SELECT summary, changes::text FROM audit_events WHERE entity_id = :id "
                                 "AND action = 'farmer.anonymised'"), {"id": f["id"]}).all()
    assert len(rows) == 1
    assert "Chidi" not in rows[0][0] and "0803" not in (rows[0][1] or "")
    # the farm (evidence) is still there
    assert len(c.get(f"/api/v1/farms?farmer_id={f['id']}").json()) == 1


# --- farmer CSV import -------------------------------------------------------------

CSV = (
    "Farmer Code,Full Name,Phone,Community,State,Consent Method,Consent Date\n"
    "F-1,Dayo Adeyemi,0803,Idanre,Ondo,signed form,2026-10-01\n"
    "F-2,Efe Okoro,,Ile-Oluji,Ondo,,\n"
    "F-1,Duplicate Code,,,,,\n"
    "F-3,,,,,,\n"
    "F-4,Funke Ade,,,,winked,\n"
    "F-5,Gbenga Ola,,,,thumbprint,31/12/2099\n"
)


def test_farmer_csv_preview_then_import_then_reimport_skips():
    c = _admin()
    files = {"file": ("farmers.csv", CSV.encode(), "text/csv")}
    r = c.post("/api/v1/imports/farmers", files=files, headers=H)
    assert r.status_code == 200, r.text
    rows = {x["row"]: x for x in r.json()["rows"]}
    assert rows[2]["status"] == "ok" and rows[2]["data"]["consent_method"] == "signed_form"
    assert rows[3]["status"] == "ok" and any("No consent" in m for m in rows[3]["messages"])
    assert rows[4]["status"] == "error"  # duplicate code in file
    assert rows[5]["status"] == "error"  # no name
    assert rows[6]["status"] == "error"  # unknown consent method
    assert rows[7]["status"] == "error"  # future date
    assert r.json()["summary"] == {"total": 6, "ok": 2, "skip": 0, "error": 4, "warnings": 1}
    assert c.get("/api/v1/farmers").json() == []  # preview saves nothing

    r = c.post("/api/v1/imports/farmers?commit=true", files={"file": ("farmers.csv", CSV.encode(), "text/csv")}, headers=H)
    assert r.json()["imported"] == 2
    names = {f["full_name"] for f in c.get("/api/v1/farmers").json()}
    assert names == {"Dayo Adeyemi", "Efe Okoro"}

    r = c.post("/api/v1/imports/farmers?commit=true", files={"file": ("farmers.csv", CSV.encode(), "text/csv")}, headers=H)
    assert r.json()["imported"] == 0 and r.json()["summary"]["skip"] == 2


def test_farmer_csv_without_a_name_column_is_refused():
    c = _admin()
    r = c.post("/api/v1/imports/farmers", files={"file": ("x.csv", b"code,phone\n1,2\n", "text/csv")}, headers=H)
    assert r.status_code == 422 and "name" in r.json()["detail"]


# --- plot import -------------------------------------------------------------------

def _fc(features):
    return json.dumps({"type": "FeatureCollection", "features": features}).encode()


def _feat(props, geom):
    return {"type": "Feature", "properties": props, "geometry": geom}


def test_plot_geojson_preview_flags_problems_and_import_links_farmers():
    c = _admin()
    c.post("/api/v1/farmers", json={"full_name": "Halima Musa", "external_ref": "F-9"}, headers=H)
    feats = [
        _feat({"plot_code": "P-1", "farmer_code": "F-9", "ProductionPlace": "Idanre"}, {"type": "Polygon", "coordinates": [_sq(5.10, 7.10)]}),
        _feat({"plot_code": "P-2", "ProducerName": "Ibrahim Sani"}, {"type": "Polygon", "coordinates": [_sq(5.12, 7.10)]}),
        _feat({"plot_code": "P-3"}, {"type": "Polygon", "coordinates": [[[5.13, 7.1], [5.131, 7.101], [5.131, 7.1], [5.13, 7.101], [5.13, 7.1]]]}),
        _feat({"plot_code": "P-4"}, {"type": "Point", "coordinates": [5.14, 7.1]}),
        _feat({"plot_code": "P-5"}, {"type": "Polygon", "coordinates": [[[7.1, 105.1], [7.101, 105.1], [7.101, 105.101], [7.1, 105.1]]]}),
        _feat({"plot_code": "P-6"}, {"type": "MultiPolygon", "coordinates": [[_sq(5.15, 7.1)], [_sq(5.16, 7.1)]]}),
        _feat({"plot_code": "P-1"}, {"type": "Polygon", "coordinates": [_sq(5.17, 7.10)]}),
    ]
    r = c.post("/api/v1/imports/plots", files={"file": ("plots.geojson", _fc(feats), "application/geo+json")}, headers=H)
    assert r.status_code == 200, r.text
    rows = {x["row"]: x for x in r.json()["rows"]}
    assert rows[1]["status"] == "ok" and rows[1]["data"]["area_hectares"] > 1
    assert rows[2]["status"] == "ok" and any("New farmer Ibrahim Sani" in m for m in rows[2]["messages"])
    assert rows[3]["status"] == "error" and "crosses itself" in rows[3]["messages"][0]
    assert rows[4]["status"] == "error" and "single point" in rows[4]["messages"][0]
    assert rows[5]["status"] == "error" and "swapped" in rows[5]["messages"][0]
    assert rows[6]["status"] == "error" and "2 separate parts" in rows[6]["messages"][0]
    assert rows[7]["status"] == "error" and "more than once" in rows[7]["messages"][0]

    r = c.post("/api/v1/imports/plots?commit=true", files={"file": ("plots.geojson", _fc(feats), "application/geo+json")}, headers=H)
    assert r.json()["imported"] == 2 and r.json()["farmers_created"] == 1
    farms = {f["name"] or "": f for f in c.get("/api/v1/farms").json()}
    assert farms["Idanre"]["farmer_name"] == "Halima Musa" and farms["Idanre"]["has_geolocation"]

    # same file again: skipped; an overlapping plot under a new code is flagged
    r = c.post("/api/v1/imports/plots", files={"file": ("plots.geojson", _fc(feats), "application/geo+json")}, headers=H)
    assert r.json()["summary"]["skip"] == 2
    over = [_feat({"plot_code": "P-NEW"}, {"type": "Polygon", "coordinates": [_sq(5.1002, 7.1002)]})]
    r = c.post("/api/v1/imports/plots", files={"file": ("o.geojson", _fc(over), "application/json")}, headers=H)
    assert any("Overlaps existing farm" in m for m in r.json()["rows"][0]["messages"])


KML = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2"><Document><Placemark><name>Kml Plot</name>
<ExtendedData><Data name="farmer_name"><value>Jide Kml</value></Data><Data name="plot_code"><value>K-1</value></Data></ExtendedData>
<Polygon><outerBoundaryIs><LinearRing><coordinates>5.2,7.1,0 5.201,7.1,0 5.201,7.101,0 5.2,7.101,0 5.2,7.1,0</coordinates></LinearRing></outerBoundaryIs></Polygon>
</Placemark></Document></kml>"""


def test_kml_import_and_entity_attacks_refused():
    c = _admin()
    r = c.post("/api/v1/imports/plots?commit=true", files={"file": ("p.kml", KML.encode(), "application/vnd.google-earth.kml+xml")}, headers=H)
    assert r.status_code == 200, r.text
    assert r.json()["imported"] == 1
    evil = '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><kml>&a;</kml>'
    r = c.post("/api/v1/imports/plots", files={"file": ("e.kml", evil.encode(), "text/xml")}, headers=H)
    assert r.status_code == 422


# --- offline sync --------------------------------------------------------------------

def _ref():
    return uuid.uuid4().hex


def test_offline_sync_is_idempotent_and_links_records_made_on_the_phone():
    c = _admin()
    fr, fm, wk = _ref(), _ref(), _ref()
    ring = [[lon, lat] for lat, lon in PLOT] + [[PLOT[0][1], PLOT[0][0]]]
    pts = [{"lat": p.lat, "lon": p.lon, "t": p.t.isoformat(), "accuracy_m": p.accuracy_m} for p in _walk()]
    items = [
        {"kind": "farmer", "client_ref": fr, "full_name": "Kemi Offline", "community": "Idanre", "consent_method": "digital"},
        {"kind": "farm", "client_ref": fm, "farmer_client_ref": fr, "name": "Offline plot", "polygon_ring": ring},
        {"kind": "walk", "client_ref": wk, "farm_client_ref": fm, "points": pts},
        {"kind": "farm", "client_ref": _ref(), "farmer_client_ref": _ref(), "name": "Orphan"},
    ]
    r = c.post("/api/v1/sync", json={"items": items}, headers=H)
    assert r.status_code == 200, r.text
    res = r.json()
    assert [x["status"] for x in res] == ["created", "created", "created", "error"]
    assert "hasn't synced" in res[3]["detail"]

    walks = c.get(f"/api/v1/farms/{res[1]['id']}/walks").json()
    assert len(walks) == 1 and walks[0]["verdict"] == "verified"
    farmer = c.get(f"/api/v1/farmers/{res[0]['id']}").json()
    assert farmer["consent_method"] == "digital" and farmer["farm_count"] == 1

    # the phone lost signal and sends everything again: nothing is duplicated
    r = c.post("/api/v1/sync", json={"items": items[:3]}, headers=H)
    assert [x["status"] for x in r.json()] == ["exists", "exists", "exists"]
    assert [x["id"] for x in r.json()] == [x["id"] for x in res[:3]]
    assert len(c.get(f"/api/v1/farms/{res[1]['id']}/walks").json()) == 1


def test_sync_refs_are_per_organization():
    a, b = _admin(), _admin()
    ref = _ref()
    ra = a.post("/api/v1/sync", json={"items": [{"kind": "farmer", "client_ref": ref, "full_name": "Org A"}]}, headers=H).json()
    rb = b.post("/api/v1/sync", json={"items": [{"kind": "farmer", "client_ref": ref, "full_name": "Org B"}]}, headers=H).json()
    assert ra[0]["status"] == rb[0]["status"] == "created" and ra[0]["id"] != rb[0]["id"]
