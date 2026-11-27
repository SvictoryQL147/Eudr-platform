"""The EU Information System GeoJSON check (no database needed)."""
from app.services.eu_geojson import check_feature_collection, to_eu_upload

SQUARE = [[5.11, 7.11], [5.112, 7.11], [5.112, 7.112], [5.11, 7.112], [5.11, 7.11]]


def fc(*features):
    return {"type": "FeatureCollection", "features": list(features)}


def poly(ring, **props):
    return {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [ring]},
            "properties": {"ProducerCountry": "NG", "ProductionPlace": "Idanre", **props}}


def codes(report):
    return {e.code for e in report.errors}


def test_a_clean_polygon_passes():
    r = check_feature_collection(fc(poly(SQUARE, Area=4.8)))
    assert r.ok and r.errors == []


def test_rejections_the_eu_lists():
    assert "not_feature_collection" in codes(check_feature_collection({"type": "Feature"}))
    line = {"type": "Feature", "geometry": {"type": "LineString", "coordinates": SQUARE}, "properties": {}}
    assert "geometry_type" in codes(check_feature_collection(fc(line)))
    assert "not_closed" in codes(check_feature_collection(fc(poly(SQUARE[:-1]))))
    bowtie = [[5.11, 7.11], [5.112, 7.112], [5.112, 7.11], [5.11, 7.112], [5.11, 7.11]]
    assert "invalid_shape" in codes(check_feature_collection(fc(poly(bowtie))))
    flat = [[5.11, 7.11], [5.111, 7.11], [5.112, 7.11], [5.11, 7.11]]
    assert "straight_line" in codes(check_feature_collection(fc(poly(flat))))
    swapped = [[y, x + 90] for x, y in SQUARE]
    assert "out_of_range" in codes(check_feature_collection(fc(poly(swapped))))
    assert "area_type" in codes(check_feature_collection(fc(poly(SQUARE, Area="3"))))
    assert "country_code" in codes(check_feature_collection(fc(poly(SQUARE, ProducerCountry="Nigeria"))))
    bad_name = poly(SQUARE)
    bad_name["properties"]["productionplace"] = "x"
    assert "property_name" in codes(check_feature_collection(fc(bad_name)))


def test_hole_and_merged_corners_are_caught():
    holed = poly(SQUARE)
    holed["geometry"]["coordinates"].append([[5.1105, 7.1105], [5.1106, 7.1105], [5.1106, 7.1106], [5.1105, 7.1105]])
    assert "hole" in codes(check_feature_collection(fc(holed)))
    # two corners 0.0000001 deg apart become one point at 6 decimals
    merged = [[5.11, 7.11], [5.1100001, 7.11], [5.112, 7.11], [5.112, 7.112], [5.11, 7.112], [5.11, 7.11]]
    assert "duplicate_points" in codes(check_feature_collection(fc(poly(merged))))


def test_points_over_four_hectares_must_be_polygons():
    pt = {"type": "Feature", "geometry": {"type": "Point", "coordinates": [5.11, 7.11]},
          "properties": {"Area": 6, "ProductionPlace": "Idanre"}}
    assert "point_over_4ha" in codes(check_feature_collection(fc(pt)))
    pt["properties"]["Area"] = 2
    assert check_feature_collection(fc(pt)).ok


def test_upload_file_keeps_only_eu_properties_and_six_decimals():
    f = poly([[5.1100004, 7.11], [5.112, 7.11], [5.112, 7.112], [5.11, 7.112], [5.1100004, 7.11]],
             Area=None, FarmId="abc", QuantityKgInShipment=480)
    out = to_eu_upload(fc(f))
    props = out["features"][0]["properties"]
    assert set(props) == {"ProducerCountry", "ProductionPlace"}
    assert out["features"][0]["geometry"]["coordinates"][0][0] == [5.11, 7.11]
    assert check_feature_collection(out).ok
