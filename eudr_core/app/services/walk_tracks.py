"""
Reads a boundary walk from the files phones and GPS apps export:

- GPX (most GPS apps, Garmin, OsmAnd, GPS Logger, Strava export):
  <trkpt lat lon><time/></trkpt>, optional accuracy in <hdop> or an
  extension such as <accuracy>.
- GeoJSON: a LineString (or MultiPoint) Feature, with times in
  properties.coordTimes / properties.times (as Strava and many loggers
  write them), or a FeatureCollection of Point features each with
  properties.time and optional properties.accuracy.

Files come from users, so XML is parsed with defusedxml (no entity
expansion or external entities) and sizes are capped.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from defusedxml import ElementTree as SafeET

from app.services.walkproof import TrackPoint

MAX_POINTS = 20_000


class TrackError(ValueError):
    pass


def _time(value) -> datetime | None:
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):  # epoch seconds or milliseconds
        v = float(value)
        return datetime.fromtimestamp(v / 1000 if v > 1e11 else v, tz=timezone.utc)
    try:
        dt = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise TrackError(f"Couldn't read the time {value!r}") from exc
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _float(value) -> float | None:
    try:
        return float(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _point(lat, lon, t=None, acc=None) -> TrackPoint:
    lat, lon = _float(lat), _float(lon)
    if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise TrackError("A point has an invalid latitude or longitude")
    return TrackPoint(lat=lat, lon=lon, t=_time(t), accuracy_m=_float(acc))


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def parse_gpx(data: bytes) -> list[TrackPoint]:
    try:
        root = SafeET.fromstring(data)
    except Exception as exc:  # defusedxml raises on entities / DTDs too
        raise TrackError("This isn't a readable GPX file") from exc
    points: list[TrackPoint] = []
    for el in root.iter():
        if _local(el.tag) not in ("trkpt", "rtept", "wpt"):
            continue
        t = acc = None
        for child in el.iter():
            name = _local(child.tag)
            if name == "time" and t is None:
                t = child.text
            elif name in ("accuracy", "hacc", "horizontal_accuracy") and acc is None:
                acc = child.text
            elif name == "hdop" and acc is None:
                # HDOP is unitless; ~5 m per unit is the usual phone rule of thumb
                h = _float(child.text)
                acc = h * 5 if h is not None else None
        points.append(_point(el.get("lat"), el.get("lon"), t, acc))
        if len(points) > MAX_POINTS:
            raise TrackError(f"The walk has more than {MAX_POINTS} points")
    if not points:
        raise TrackError("No track points found in the GPX file")
    return points


def parse_geojson(data: bytes | str | dict) -> list[TrackPoint]:
    try:
        obj = data if isinstance(data, dict) else json.loads(data)
    except (ValueError, UnicodeDecodeError) as exc:
        raise TrackError("This isn't a readable GeoJSON file") from exc

    if obj.get("type") == "FeatureCollection":
        feats = obj.get("features") or []
        lines = [f for f in feats if (f.get("geometry") or {}).get("type") in ("LineString", "MultiPoint")]
        if lines:
            return parse_geojson(lines[0])
        points = []
        for f in feats:
            g = f.get("geometry") or {}
            if g.get("type") != "Point":
                continue
            p = f.get("properties") or {}
            lon, lat = g["coordinates"][:2]
            points.append(_point(lat, lon, p.get("time") or p.get("timestamp"), p.get("accuracy") or p.get("accuracy_m")))
        if not points:
            raise TrackError("No walk found in the GeoJSON file")
        if len(points) > MAX_POINTS:
            _too_many()
        return points

    feature_props = (obj.get("properties") or {}) if obj.get("type") == "Feature" else {}
    geom = obj.get("geometry") if obj.get("type") == "Feature" else obj
    if not geom or geom.get("type") not in ("LineString", "MultiPoint"):
        raise TrackError("The GeoJSON needs a LineString (the walked path)")
    coords = geom.get("coordinates") or []
    if len(coords) > MAX_POINTS:
        _too_many()
    times = feature_props.get("coordTimes") or feature_props.get("times") or []
    accs = feature_props.get("accuracies") or feature_props.get("accuracy") or []
    if not isinstance(accs, list):
        accs = []
    out = []
    for i, c in enumerate(coords):
        lon, lat = c[0], c[1]
        out.append(_point(lat, lon, times[i] if i < len(times) else None, accs[i] if i < len(accs) else None))
    return out


def _too_many():
    raise TrackError(f"The walk has more than {MAX_POINTS} points")


def parse_track_file(filename: str, data: bytes) -> tuple[str, list[TrackPoint]]:
    name = (filename or "").lower()
    head = data.lstrip()[:1]
    if name.endswith(".gpx") or head == b"<":
        return "gpx", parse_gpx(data)
    if name.endswith((".geojson", ".json")) or head in (b"{", b"["):
        return "geojson", parse_geojson(data)
    raise TrackError("Upload a .gpx or .geojson file")
