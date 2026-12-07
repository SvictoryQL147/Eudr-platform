"""
Builds ONE fully compliant sample shipment on your LOCAL database, so you can
try the end of the flow in the app yourself: risk assessment, declare, buyer
link, the buyer's reply, revoke, and the history log.

    python -m scripts.seed_compliant

Then open http://localhost:3000 and sign in with
    compliant@alatrace.test / sample-password-2026
and open shipment ALA-SAMPLE-0001 (readiness 100/100, not yet declared).

What it creates: an organisation "Sample Cocoa Cooperative (TEST DATA)", three
farmers with ID and land documents, three mapped plots in Idanre (Ondo),
harvests, weighed collections, GPS boundary walks, one batch and one shipment
with an export certificate.

Deforestation screening can't run offline, so this script writes sample
"low risk" screening results straight into the database, marked as sample
data. That is why it ONLY runs against a database on this computer
(localhost): fake screening results must never reach your live database.
Run it again to get a fresh shipment (each run makes a new sample account if
the email is taken).
"""
import math
import random
import sys
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

from fastapi.testclient import TestClient

from app.database import SessionLocal, resolve_database_url
from app.main import app
from app.models import core as m
from app.services.deforestation import polygon_hash

PASSWORD = "sample-password-2026"
PLOTS = [  # farmer, plot name, lat, lon, size in degrees
    ("Adebayo Ogunleye", "Idanre North Plot", 7.1120, 5.1105, 0.0011),
    ("Funmilayo Akinola", "Owena River Plot", 7.1180, 5.1210, 0.0009),
    ("Emeka Okafor", "Ile-Oluji Ridge Plot", 7.1045, 5.1302, 0.0010),
]


def _local_only() -> None:
    host = (urlparse(resolve_database_url().replace("+psycopg2", "")).hostname or "").lower()
    if host not in ("localhost", "127.0.0.1", "::1", "db", "postgres"):
        sys.exit(
            f"Refusing to run: the database is '{host}', not this computer.\n"
            "This script writes SAMPLE screening results and must only touch a local test database.\n"
            "In PowerShell run:  Remove-Item Env:EUDR_DATABASE_URL  and try again."
        )


def _walk_gpx(ring_lonlat, seed: int) -> bytes:
    """A believable GPS walk around the plot: a point every ~4 m, ~1.1 m/s, small noise."""
    rnd = random.Random(seed)
    ring = [(lat, lon) for lon, lat in ring_lonlat]
    t = datetime(2026, 10, 18, 8, 0, tzinfo=timezone.utc)
    rows = []
    for (a_lat, a_lon), (b_lat, b_lon) in zip(ring, ring[1:] + ring[:1]):
        n = max(1, int(math.hypot(b_lat - a_lat, b_lon - a_lon) / 0.00004))
        for i in range(n):
            f = i / n
            lat = a_lat + (b_lat - a_lat) * f + rnd.uniform(-0.000012, 0.000012)
            lon = a_lon + (b_lon - a_lon) * f + rnd.uniform(-0.000012, 0.000012)
            rows.append(f'<trkpt lat="{lat:.7f}" lon="{lon:.7f}"><time>{t:%Y-%m-%dT%H:%M:%SZ}</time><hdop>1.0</hdop></trkpt>')
            t += timedelta(seconds=4)
    rows.append(f'<trkpt lat="{ring[0][0]:.7f}" lon="{ring[0][1]:.7f}"><time>{t:%Y-%m-%dT%H:%M:%SZ}</time><hdop>1.0</hdop></trkpt>')
    return ('<?xml version="1.0"?><gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>'
            + "".join(rows) + "</trkseg></trk></gpx>").encode()


def main() -> int:
    _local_only()
    c = TestClient(app)
    c.headers["X-Requested-With"] = "XMLHttpRequest"

    def post(path, body=None, **kw):
        r = c.post(path, json=body) if body is not None else c.post(path, **kw)
        if r.status_code >= 400:
            sys.exit(f"{path} failed ({r.status_code}): {r.text}")
        return r.json()

    email = "compliant@alatrace.test"
    r = c.post("/api/v1/auth/register", json={"organization_name": "Sample Cocoa Cooperative (TEST DATA)",
                                              "name": "Sample Admin", "email": email, "password": PASSWORD})
    if r.status_code == 409:
        email = f"compliant{random.randint(1000, 9999)}@alatrace.test"
        r = c.post("/api/v1/auth/register", json={"organization_name": "Sample Cocoa Cooperative (TEST DATA)",
                                                  "name": "Sample Admin", "email": email, "password": PASSWORD})
    if r.status_code >= 400:
        sys.exit(f"Sign-up failed ({r.status_code}): {r.text}")
    token = r.json().get("access_token")
    if token:
        c.headers["Authorization"] = f"Bearer {token}"

    agent = post("/api/v1/users", {"name": "Bola Adeyemi (sample)", "email": f"agent{random.randint(1, 99999)}@alatrace.test",
                                   "role": "field_agent"})["id"]
    farms, inputs = [], []
    for i, (name, plot, lat, lon, d) in enumerate(PLOTS):
        farmer = post("/api/v1/farmers", {"full_name": name, "national_id_number": f"SAMPLE-NIN-{i}000{i}",
                                          "phone_number": f"+2348000000{i}0", "community": "Idanre, Ondo State",
                                          "consent_method": "signed_form"})["id"]
        post("/api/v1/documents", {"document_type": "farmer_id", "linked_to_type": "farmer", "linked_to_id": farmer,
                                   "object_key": f"sample-id-card-{i}"})
        post("/api/v1/documents", {"document_type": "land_title", "linked_to_type": "farmer", "linked_to_id": farmer,
                                   "object_key": f"sample-land-agreement-{i}"})
        ring = [[lon, lat], [lon + d, lat], [lon + d * 1.05, lat + d], [lon - d * 0.05, lat + d * 0.95]]
        farm = post("/api/v1/farms", {"farmer_id": farmer, "name": plot, "polygon_ring": ring})["id"]
        farms.append(farm)
        post("/api/v1/harvests", {"farm_id": farm, "harvest_date": "2026-10-15", "quantity_kg": 620 + i * 60})
        post(f"/api/v1/farms/{farm}/walks/upload",
             files={"file": ("walk.gpx", _walk_gpx(ring, seed=i), "application/gpx+xml")}, data={"agent_user_id": agent})
        kg = 580 + i * 60
        ce = post("/api/v1/collection-events", {"farm_id": farm, "agent_user_id": agent, "weight_kg": kg,
                                                "location_recorded": True, "collected_at": "2026-10-20T09:30:00Z"})["id"]
        inputs.append({"collection_event_id": ce, "quantity_kg": kg})

    batch = post("/api/v1/batches", {"output_kg": sum(x["quantity_kg"] for x in inputs), "inputs": inputs})["id"]
    ship = post("/api/v1/shipments", {"destination_country": "Netherlands", "buyer_name": "Sample Importer BV",
                                      "reference": "ALA-SAMPLE-0001", "batch_ids": [batch]})["id"]
    post("/api/v1/documents", {"document_type": "export_certificate", "linked_to_type": "shipment",
                               "linked_to_id": ship, "object_key": "sample-export-certificate"})

    with SessionLocal() as db:
        for fid in farms:
            f = db.get(m.Farm, fid)
            db.add(m.FarmScreening(
                organization_id=f.organization_id, farm_id=fid, provider="whisp", commodity="cocoa", risk="low",
                indicators={"treecover_2020": "no", "commodities_2020": "yes",
                            "disturbance_before_2020": "no", "disturbance_after_2020": "no"},
                details={"sample": True, "note": "Inserted by scripts.seed_compliant for local testing. Not a real screening."},
                polygon_hash=polygon_hash(f)))
        db.commit()

    res = post(f"/api/v1/shipments/{ship}/assess", {})
    print(f"\nSample shipment ALA-SAMPLE-0001 ready: score {res['score']}/100, blocked: {res['is_blocked']}")
    print("\nOpen http://localhost:3000 and sign in with")
    print(f"    {email}")
    print(f"    {PASSWORD}")
    print(f"then go to Shipments > ALA-SAMPLE-0001  (http://localhost:3000/shipments/{ship})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
