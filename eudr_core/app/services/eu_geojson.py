"""
Checks a plot GeoJSON file against the EU Information System's rules
before anyone tries to upload it with a due diligence statement (DDS).

Source: "EUDR GeoJSON File Description" (European Commission, version of
29 May 2026, eudr.webcloud.ec.europa.eu/tracesnt/help/eudr-documentation/
operator/geojson-description.html). The rules it states, and what we check:

  * a FeatureCollection; geometry types Point, MultiPoint, Polygon,
    MultiPolygon only (LineString is rejected)
  * WGS84 longitude, latitude; latitude within +/-90, longitude within +/-180
  * the system keeps 6 decimal places, so points that collapse into one at
    6 decimals make a broken shape
  * polygons closed, at least 4 positions, no holes, no self-crossing, not a
    straight line (zero area)
  * property names are case-sensitive: ProductionPlace, Area, ProducerName,
    ProducerCountry. Area must be a number, not a string. ProducerCountry is
    an ISO 3166 alpha-2 code
  * 25 MB per DDS, all GeoJSON files together
  * the EUDR itself: a plot over 4 ha must be a polygon, not a point

The EU system ignores other properties, so our extra ones (FarmId,
QuantityKgInShipment...) are allowed. to_eu_upload() strips them anyway for
the file that goes into TRACES, to keep it small and plain.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

from shapely.geometry import shape
from shapely.validation import explain_validity

MAX_BYTES = 25 * 1024 * 1024
ALLOWED_TYPES = {"Point", "MultiPoint", "Polygon", "MultiPolygon"}
EU_PROPERTIES = ("ProducerName", "ProducerCountry", "ProductionPlace", "Area")
# Common wrong spellings the EU system silently ignores (its error list names
# "productionplace" as an example).
_KNOWN_LOWER = {p.lower(): p for p in EU_PROPERTIES}
POINT_LIMIT_HA = 4.0


@dataclass
class GeoIssue:
    code: str
    message: str
    feature: int | None = None  # index in features, None = whole file
    farm_id: str | None = None
    farm_name: str | None = None


@dataclass
class GeoReport:
    ok: bool
    feature_count: int
    size_bytes: int
    errors: list[GeoIssue] = field(default_factory=list)
    warnings: list[GeoIssue] = field(default_factory=list)
    spec: str = "EUDR GeoJSON File Description, European Commission, 29 May 2026"

    def to_dict(self) -> dict:
        return asdict(self)


def _r6(v: float) -> float:
    return round(float(v), 6)


def _positions_ok(coords, depth: int) -> bool:
    """True if every position at the given nesting depth is [lon, lat] numbers."""
    if depth == 0:
        return (
            isinstance(coords, (list, tuple))
            and len(coords) >= 2
            and all(isinstance(c, (int, float)) and not isinstance(c, bool) for c in coords[:2])
        )
    return isinstance(coords, (list, tuple)) and len(coords) > 0 and all(_positions_ok(c, depth - 1) for c in coords)


_DEPTH = {"Point": 0, "MultiPoint": 1, "Polygon": 2, "MultiPolygon": 3}


def _all_positions(coords, depth: int):
    if depth == 0:
        yield coords
    else:
        for c in coords:
            yield from _all_positions(c, depth - 1)


def _rings(geom: dict):
    if geom["type"] == "Polygon":
        yield from ((0, i, r) for i, r in enumerate(geom["coordinates"]))
    elif geom["type"] == "MultiPolygon":
        for p, poly in enumerate(geom["coordinates"]):
            yield from ((p, i, r) for i, r in enumerate(poly))


def _rounded(geom: dict) -> dict:
    depth = _DEPTH[geom["type"]]

    def walk(c, d):
        return [_r6(c[0]), _r6(c[1])] if d == 0 else [walk(x, d - 1) for x in c]

    return {"type": geom["type"], "coordinates": walk(geom["coordinates"], depth)}


def _area_ha(geom: dict) -> float | None:
    """Rough area in hectares: degrees scaled to metres around the plot's
    own latitude. Good to a few percent at plot size, enough for a warning."""
    import math

    from shapely.affinity import scale

    g = shape(geom)
    lat = g.centroid.y
    m_per_deg = 111_320.0
    return abs(scale(g, xfact=m_per_deg * math.cos(math.radians(lat)), yfact=m_per_deg, origin=(0, 0)).area) / 10_000


def check_feature_collection(fc, size_bytes: int | None = None) -> GeoReport:
    errors: list[GeoIssue] = []
    warnings: list[GeoIssue] = []
    if size_bytes is None:
        size_bytes = len(json.dumps(fc).encode("utf-8"))

    if not isinstance(fc, dict) or fc.get("type") != "FeatureCollection" or not isinstance(fc.get("features"), list):
        errors.append(GeoIssue("not_feature_collection", "The file must be a GeoJSON FeatureCollection with a features list."))
        return GeoReport(False, 0, size_bytes, errors, warnings)

    features = fc["features"]
    if not features:
        errors.append(GeoIssue("no_plots", "There are no mapped plots in this file."))
    if size_bytes > MAX_BYTES:
        errors.append(GeoIssue("too_large", f"The file is {size_bytes / 1_048_576:.1f} MB; the EU system accepts 25 MB per statement."))

    for i, feat in enumerate(features):
        props = feat.get("properties") or {} if isinstance(feat, dict) else {}
        where = {"feature": i, "farm_id": props.get("FarmId"), "farm_name": props.get("FarmName") or props.get("ProductionPlace")}
        label = where["farm_name"] or f"Plot {i + 1}"

        def err(code, msg):
            errors.append(GeoIssue(code, f"{label}: {msg}", **where))

        def warn(code, msg):
            warnings.append(GeoIssue(code, f"{label}: {msg}", **where))

        if not isinstance(feat, dict) or feat.get("type") != "Feature":
            err("not_feature", "not a GeoJSON Feature.")
            continue
        geom = feat.get("geometry")
        if not isinstance(geom, dict) or geom.get("type") not in ALLOWED_TYPES:
            gt = geom.get("type") if isinstance(geom, dict) else None
            err("geometry_type", f"geometry type {gt!r} isn't accepted (use Point, MultiPoint, Polygon or MultiPolygon).")
            continue
        depth = _DEPTH[geom["type"]]
        if not _positions_ok(geom.get("coordinates"), depth):
            err("bad_coordinates", "coordinates are missing or aren't numbers.")
            continue
        if any(not (-180 <= p[0] <= 180 and -90 <= p[1] <= 90) for p in _all_positions(geom["coordinates"], depth)):
            err("out_of_range", "a coordinate is outside latitude +/-90 or longitude +/-180 (are longitude and latitude swapped?).")
            continue

        # Properties: names are case-sensitive, Area is a number, country is ISO2
        for key in props:
            if key not in EU_PROPERTIES and key.lower() in _KNOWN_LOWER:
                err("property_name", f"property {key!r} must be spelled {_KNOWN_LOWER[key.lower()]!r} or the EU system ignores it.")
        if "Area" in props and props["Area"] is not None and (
            isinstance(props["Area"], bool) or not isinstance(props["Area"], (int, float))
        ):
            err("area_type", "Area must be a number (like 3), not text (like \"3\").")
        country = props.get("ProducerCountry")
        if country is not None and not (isinstance(country, str) and len(country) == 2 and country.isalpha() and country.isupper()):
            err("country_code", f"ProducerCountry {country!r} must be a two-letter ISO code such as NG.")
        if not props.get("ProductionPlace"):
            warn("no_place_name", "no ProductionPlace name (recommended by the EU system).")

        rounded = _rounded(geom)
        if geom["type"] in ("Point", "MultiPoint"):
            area = props.get("Area")
            if isinstance(area, (int, float)) and not isinstance(area, bool) and area > POINT_LIMIT_HA:
                err("point_over_4ha", f"a {area:g} ha plot is given as a point; plots over 4 ha must be mapped as a polygon.")
            elif area is None:
                warn("point_no_area", "a point with no Area; the EU system will assume 4 ha.")
            continue

        bad = False
        for poly_i, ring_i, ring in _rings(rounded):
            if ring_i > 0:
                err("hole", "the shape has a hole in it, which the EU system rejects. Split it into two shapes without holes.")
                bad = True
                break
            if len(ring) < 4:
                err("too_few_points", "a polygon needs at least 4 positions (3 corners plus the first repeated).")
                bad = True
                break
            if ring[0] != ring[-1]:
                err("not_closed", "the polygon isn't closed (the first and last positions must be the same).")
                bad = True
                break
            if any(ring[j] == ring[j + 1] for j in range(len(ring) - 1)):
                err("duplicate_points", "two corners land on the same spot at 6 decimal places; remove one of them.")
                bad = True
                break
        if bad:
            continue
        g = shape(rounded)
        if g.convex_hull.area == 0:
            err("straight_line", "the corners lie on a straight line, so the shape has no area.")
            continue
        if not g.is_valid:
            err("invalid_shape", f"the boundary crosses or folds over itself ({explain_validity(g)}).")
            continue
        ha = _area_ha(rounded)
        if ha is not None and ha < 0.01:
            warn("tiny", f"the plot is only {ha * 10_000:.0f} square metres; check the boundary.")

    return GeoReport(not errors, len(features), size_bytes, errors, warnings)


def to_eu_upload(fc: dict) -> dict:
    """The plain file for the EU system: our features with only the EU's
    own property names, coordinates at 6 decimals, null values dropped."""
    out = []
    for feat in fc.get("features", []):
        geom = feat.get("geometry") or {}
        if geom.get("type") not in ALLOWED_TYPES:
            continue
        props = {k: v for k, v in (feat.get("properties") or {}).items() if k in EU_PROPERTIES and v is not None}
        out.append({"type": "Feature", "geometry": _rounded(geom), "properties": props})
    return {"type": "FeatureCollection", "features": out}
