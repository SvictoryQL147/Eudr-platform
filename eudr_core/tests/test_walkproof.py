"""WalkProof inside Ala Trace: the verification logic, file parsing and API."""
import math
import random
from datetime import datetime, timedelta, timezone

import pytest

from app.services.walk_tracks import TrackError, parse_geojson, parse_gpx, parse_track_file
from app.services.walkproof import TrackPoint, verify_walk

# A ~110 m x 110 m plot near Idanre, Ondo State, as (lat, lon)
LAT0, LON0, D = 7.1000, 5.1000, 0.001
PLOT = [(LAT0, LON0), (LAT0, LON0 + D), (LAT0 + D, LON0 + D), (LAT0 + D, LON0)]
T0 = datetime(2026, 11, 20, 8, 0, tzinfo=timezone.utc)


def _walk(ring=PLOT, step_deg=0.00005, secs=4.0, acc=5.0, noise=0.000015, seed=1, times=True, scale=1.0, shift=(0, 0)):
    """A realistic walk around `ring`: a point every ~5 m, ~1.3 m/s, GPS noise."""
    rnd = random.Random(seed)
    cy = sum(p[0] for p in ring) / len(ring)
    cx = sum(p[1] for p in ring) / len(ring)
    ring = [(cy + (la - cy) * scale + shift[0], cx + (lo - cx) * scale + shift[1]) for la, lo in ring]
    pts, t = [], T0
    for (a_lat, a_lon), (b_lat, b_lon) in zip(ring, ring[1:] + ring[:1]):
        n = max(1, int(math.hypot(b_lat - a_lat, b_lon - a_lon) / step_deg))
        for i in range(n):
            f = i / n
            pts.append(TrackPoint(a_lat + (b_lat - a_lat) * f + rnd.uniform(-noise, noise),
                                  a_lon + (b_lon - a_lon) * f + rnd.uniform(-noise, noise),
                                  t if times else None, acc))
            t += timedelta(seconds=secs)
    pts.append(TrackPoint(ring[0][0], ring[0][1], t if times else None, acc))
    return pts


def _check(result, check_id):
    return next(c for c in result.checks if c.id == check_id)


def test_a_genuine_walk_is_verified():
    r = verify_walk(_walk(), PLOT)
    assert r.verdict == "verified", r.summary
    assert r.overlap_ratio > 0.9 and r.perimeter_coverage > 0.95 and r.closure_gap_m < 15


def test_a_track_with_no_times_needs_review():
    # what a boundary traced on a computer looks like
    r = verify_walk(_walk(times=False), PLOT)
    assert r.verdict == "needs_review" and _check(r, "timestamps").status == "warn"


def test_a_jump_across_the_map_fails():
    pts = _walk()
    pts[40] = TrackPoint(pts[40].lat + 0.05, pts[40].lon, pts[40].t, 5.0)  # 5 km jump in 4 s
    r = verify_walk(pts, PLOT)
    assert r.verdict == "failed" and _check(r, "speed").status == "fail"


def test_driving_round_the_plot_fails():
    r = verify_walk(_walk(secs=0.25), PLOT)  # ~20 m/s
    assert r.verdict == "failed"


def test_mock_location_fails():
    r = verify_walk(_walk(), PLOT, mock_location=True)
    assert r.verdict == "failed" and _check(r, "mock_location").status == "fail"


def test_poor_gps_under_canopy_needs_review():
    r = verify_walk(_walk(acc=35.0), PLOT)
    assert r.verdict == "needs_review" and _check(r, "accuracy").status == "warn"


def test_a_small_loop_in_one_corner_is_not_verified():
    corner = [(LAT0, LON0), (LAT0, LON0 + D / 3), (LAT0 + D / 3, LON0 + D / 3), (LAT0 + D / 3, LON0)]
    r = verify_walk(_walk(ring=corner, step_deg=0.00002), PLOT)
    assert r.verdict == "failed" and r.perimeter_coverage < 0.5


def test_a_plot_drawn_too_big_is_partial():
    r = verify_walk(_walk(scale=0.85), PLOT)  # walked plot is ~72% of the drawn area
    assert r.verdict == "partial", r.summary


def test_step_count_must_match_distance():
    assert _check(verify_walk(_walk(), PLOT, step_count=600), "steps").status == "pass"
    r = verify_walk(_walk(), PLOT, step_count=20)
    assert r.verdict == "failed" and _check(r, "steps").status == "fail"


# --- file parsing -----------------------------------------------------------


def _gpx(points, hdop=False):
    rows = "".join(
        f'<trkpt lat="{p.lat}" lon="{p.lon}"><time>{p.t.isoformat().replace("+00:00", "Z")}</time>'
        + (f"<hdop>1.0</hdop>" if hdop else "")
        + "</trkpt>"
        for p in points
    )
    return f'<?xml version="1.0"?><gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>{rows}</trkseg></trk></gpx>'.encode()


def test_gpx_is_read_with_times_and_accuracy():
    pts = parse_gpx(_gpx(_walk(), hdop=True))
    assert len(pts) > 50 and pts[0].t == T0 and pts[0].accuracy_m == 5.0


def test_geojson_linestring_with_coord_times():
    w = _walk()
    feature = {"type": "Feature", "properties": {"coordTimes": [p.t.isoformat() for p in w]},
               "geometry": {"type": "LineString", "coordinates": [[p.lon, p.lat] for p in w]}}
    pts = parse_geojson(feature)
    assert len(pts) == len(w) and pts[5].t == w[5].t


def test_malicious_xml_is_refused():
    bomb = b'<?xml version="1.0"?><!DOCTYPE lolz [<!ENTITY lol "lol"><!ENTITY lol2 "&lol;&lol;&lol;">]><gpx>&lol2;</gpx>'
    with pytest.raises(TrackError):
        parse_gpx(bomb)
    xxe = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/passwd">]><gpx><trk><trkseg><trkpt lat="1" lon="1"><name>&e;</name></trkpt></trkseg></trk></gpx>'
    with pytest.raises(TrackError):
        parse_gpx(xxe)


def test_unknown_file_type_is_refused():
    with pytest.raises(TrackError):
        parse_track_file("walk.csv", b"lat,lon\n1,2")


# --- API (needs Postgres+PostGIS) ---------------------------------------------

from tests.test_real_database_integration import (  # noqa: E402,F401  (fixtures)
    _clean_chain,
    agent_id,
    anon,
    client,
    db,
    pytestmark as _db_mark,
    session,
)

needs_db = _db_mark


def _plot_farm(client):
    farmer = client.post("/api/v1/farmers", json={"full_name": "Walk Farmer", "national_id_number": "W1", "phone_number": "+234"}).json()["id"]
    ring = [[lon, lat] for lat, lon in PLOT]
    return client.post("/api/v1/farms", json={"farmer_id": farmer, "name": "Walked Plot", "polygon_ring": ring}).json()["id"]


@needs_db
def test_upload_gpx_records_a_verified_walk(client, agent_id):
    farm = _plot_farm(client)
    r = client.post(f"/api/v1/farms/{farm}/walks/upload", files={"file": ("walk.gpx", _gpx(_walk(), hdop=True), "application/gpx+xml")},
                    data={"agent_user_id": agent_id})
    assert r.status_code == 201, r.text
    assert r.json()["verdict"] == "verified" and r.json()["current_boundary"] is True
    walks = client.get(f"/api/v1/farms/{farm}/walks").json()
    assert len(walks) == 1 and walks[0]["track"] is None
    detail = client.get(f"/api/v1/walks/{walks[0]['id']}").json()
    assert len(detail["track"]) == detail["point_count"]
    actions = [e["action"] for e in client.get("/api/v1/audit", params={"entity_id": farm}).json()]
    assert "farm.boundary_walked" in actions


@needs_db
def test_app_route_and_redraw_marks_walk_as_old_boundary(client):
    farm = _plot_farm(client)
    pts = [{"lat": p.lat, "lon": p.lon, "t": p.t.isoformat(), "accuracy_m": p.accuracy_m} for p in _walk()]
    r = client.post(f"/api/v1/farms/{farm}/walks", json={"points": pts, "mock_location": False, "step_count": 600})
    assert r.status_code == 201 and r.json()["verdict"] == "verified"
    bigger = [[LON0, LAT0], [LON0 + 2 * D, LAT0], [LON0 + 2 * D, LAT0 + 2 * D], [LON0, LAT0 + 2 * D]]
    client.patch(f"/api/v1/farms/{farm}", json={"polygon_ring": bigger})
    assert client.get(f"/api/v1/farms/{farm}/walks").json()[0]["current_boundary"] is False


@needs_db
def test_walks_never_change_the_readiness_score_and_show_in_the_pack(client, agent_id):
    ids = _clean_chain(client, agent_id)
    sid, farm = ids["shipment_id"], ids["farm_id"]
    before = client.post(f"/api/v1/shipments/{sid}/assess").json()
    farm_ring = client.get(f"/api/v1/farms/{farm}").json()["polygon_ring"]
    walk = _walk(ring=[(lat, lon) for lon, lat in farm_ring[:4]], step_deg=0.00002)
    client.post(f"/api/v1/farms/{farm}/walks/upload", files={"file": ("w.gpx", _gpx(walk), "application/gpx+xml")})
    after = client.post(f"/api/v1/shipments/{sid}/assess").json()
    assert after["score"] == before["score"] and len(after["findings"]) == len(before["findings"])
    pack = client.get(f"/api/v1/shipments/{sid}/evidence-pack").json()
    assert pack["boundary_walks"]["summary"]["plots_walked"] == 1


@needs_db
def test_walks_are_refused_on_unmapped_farms_and_other_orgs(client, anon):
    farmer = client.post("/api/v1/farmers", json={"full_name": "No Map"}).json()["id"]
    farm = client.post("/api/v1/farms", json={"farmer_id": farmer}).json()["id"]
    r = client.post(f"/api/v1/farms/{farm}/walks/upload", files={"file": ("w.gpx", _gpx(_walk()), "application/gpx+xml")})
    assert r.status_code == 422
    other = anon.post("/api/v1/auth/register", json={"organization_name": "Other Coop", "name": "Other Admin", "email": f"o{random.randint(1, 10**9)}@x.ng",
                                                     "password": "other-password-99"}).json()["access_token"]
    r = anon.get(f"/api/v1/farms/{farm}/walks", headers={"Authorization": f"Bearer {other}"})
    assert r.status_code == 404


@needs_db
def test_the_database_refuses_to_change_or_delete_a_walk(client, db):
    from sqlalchemy import text

    farm = _plot_farm(client)
    client.post(f"/api/v1/farms/{farm}/walks/upload", files={"file": ("w.gpx", _gpx(_walk()), "application/gpx+xml")})
    for sql in ("UPDATE boundary_walks SET verdict = 'verified' WHERE farm_id = :f", "DELETE FROM boundary_walks WHERE farm_id = :f"):
        with pytest.raises(Exception):
            db.execute(text(sql), {"f": farm})
            db.commit()
        db.rollback()
