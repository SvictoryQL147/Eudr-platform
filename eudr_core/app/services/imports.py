"""
Bulk import of farmers (CSV) and farm boundaries (GeoJSON or KML).

Exporters often already hold hundreds or thousands of mapped plots from an
earlier project, in a spreadsheet and a GIS file. Redrawing them one by one
would stop them using Ala Trace, so they upload the files instead.

Each import runs in two steps with the same code: a preview that checks
every row and says what will happen to it, then the import itself, which
saves only the rows the preview passed. Rows that were imported before
(same farmer code or plot code) are skipped, so the same file can be sent
again safely after fixing errors.
"""
from __future__ import annotations

import csv
import io
import json
import re
import xml.etree.ElementTree as ET

from defusedxml import ElementTree as SafeET
from defusedxml.common import DefusedXmlException
from dataclasses import dataclass, field
from datetime import date, datetime, timezone

from shapely.geometry import Polygon, shape
from shapely.strtree import STRtree
from shapely.validation import explain_validity

from app.models.core import CONSENT_METHODS

MAX_BYTES = 10 * 1024 * 1024
MAX_ROWS = 5000

# --- shared -----------------------------------------------------------------


@dataclass
class Row:
    row: int
    status: str = "ok"  # ok | skip | error
    messages: list[str] = field(default_factory=list)
    data: dict = field(default_factory=dict)

    def error(self, msg: str):
        self.status = "error"
        self.messages.append(msg)

    def warn(self, msg: str):
        self.messages.append(msg)

    def skip(self, msg: str):
        if self.status != "error":
            self.status = "skip"
        self.messages.append(msg)


class ImportError_(ValueError):
    """The whole file can't be read (wrong format, too big, no rows)."""


def _decode(raw: bytes) -> str:
    if len(raw) > MAX_BYTES:
        raise ImportError_("The file is larger than 10 MB. Split it into smaller files.")
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ImportError_("Couldn't read the file's text encoding. Save it as UTF-8.")


def _key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


def _clean(v) -> str | None:
    if v is None:
        return None
    v = str(v).strip()
    return v or None


# --- farmers CSV ---------------------------------------------------------------

FARMER_COLUMNS = {
    "external_ref": ["farmercode", "code", "farmerid", "externalref", "id"],
    "full_name": ["fullname", "name", "farmername", "producername"],
    "phone_number": ["phone", "phonenumber", "mobile", "telephone"],
    "national_id_number": ["nationalid", "nationalidnumber", "nin", "idnumber"],
    "community": ["community", "village", "town"],
    "state": ["state", "region"],
    "consent_method": ["consentmethod", "consent"],
    "consent_given_at": ["consentdate", "consentgivenat", "consentgiven"],
}

FARMER_TEMPLATE = "farmer_code,full_name,phone,national_id,community,state,consent_method,consent_date\n" \
    "F-0001,Adebayo Ogunleye,08030000000,,Idanre,Ondo,signed_form,2026-11-02\n"

_CONSENT_ALIASES = {_key(k): k for k in CONSENT_METHODS} | {_key(v): k for k, v in CONSENT_METHODS.items()} | {
    "signed": "signed_form", "form": "signed_form", "thumb": "thumbprint", "verbal": "verbal_recorded",
    "phone": "digital", "app": "digital", "tablet": "digital"}


def _parse_date(v: str) -> datetime | None:
    v = v.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y/%m/%d"):
        try:
            d = datetime.strptime(v, fmt)
            return d.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def parse_farmers_csv(raw: bytes, existing_codes: set[str]) -> list[Row]:
    text = _decode(raw)
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    if not reader.fieldnames:
        raise ImportError_("The file has no header row.")
    colmap: dict[str, str] = {}
    for header in reader.fieldnames:
        k = _key(header)
        for field_name, aliases in FARMER_COLUMNS.items():
            if k in aliases and field_name not in colmap:
                colmap[field_name] = header
    if "full_name" not in colmap:
        raise ImportError_("Couldn't find a name column. Use the template: the farmer's name goes in full_name.")

    rows: list[Row] = []
    seen_codes: set[str] = set()
    today = datetime.now(timezone.utc)
    for i, rec in enumerate(reader, start=2):  # row 1 is the header
        if i - 1 > MAX_ROWS:
            raise ImportError_(f"More than {MAX_ROWS:,} rows. Split the file into smaller files.")
        if not any(_clean(v) for v in rec.values() if isinstance(v, str)):
            continue
        r = Row(row=i)
        get = lambda f: _clean(rec.get(colmap[f])) if f in colmap else None  # noqa: E731
        name = get("full_name")
        if not name or len(name) < 2:
            r.error("Name is missing")
        elif len(name) > 255:
            r.error("Name is longer than 255 characters")
        code = get("external_ref")
        if code:
            if len(code) > 128:
                r.error("Farmer code is longer than 128 characters")
            elif code in seen_codes:
                r.error(f"Farmer code {code} appears more than once in this file")
            elif code in existing_codes:
                r.skip(f"Farmer {code} is already in Ala Trace")
            seen_codes.add(code)
        method_raw = get("consent_method")
        method = None
        if method_raw:
            method = _CONSENT_ALIASES.get(_key(method_raw))
            if not method:
                r.error(f"Consent method \"{method_raw}\" isn't recognised. Use one of: {', '.join(CONSENT_METHODS)}")
        consent_at = None
        date_raw = get("consent_given_at")
        if date_raw:
            consent_at = _parse_date(date_raw)
            if not consent_at:
                r.error(f"Consent date \"{date_raw}\" isn't a date. Use YYYY-MM-DD, e.g. 2026-11-02")
            elif consent_at > today:
                r.error("Consent date is in the future")
            elif not method:
                r.error("A consent date needs a consent method too")
        if method and not consent_at:
            consent_at = today
        if not method and r.status != "error":
            r.warn("No consent recorded: record it before this farmer's data is shared")
        for f, limit in (("phone_number", 64), ("national_id_number", 128), ("community", 255), ("state", 128)):
            v = get(f)
            if v and len(v) > limit:
                r.error(f"{f.replace('_', ' ').capitalize()} is too long")
        r.data = {
            "external_ref": code,
            "full_name": name,
            "phone_number": get("phone_number"),
            "national_id_number": get("national_id_number"),
            "community": get("community"),
            "state": get("state"),
            "consent_method": method,
            "consent_given_at": consent_at.isoformat() if consent_at else None,
        }
        rows.append(r)
    if not rows:
        raise ImportError_("The file has a header but no farmer rows.")
    return rows


# --- plots: GeoJSON or KML --------------------------------------------------------

PLOT_PROPS = {
    "external_ref": ["plotcode", "farmcode", "plotid", "farmid", "code", "id"],
    "name": ["plotname", "farmname", "productionplace", "name"],
    "farmer_ref": ["farmercode", "producercode", "farmerid", "producerid"],
    "farmer_name": ["farmername", "producername", "farmer", "producer", "owner"],
}

MIN_HA = 0.01
LARGE_HA = 50.0


def _area_ha(poly: Polygon) -> float:
    from app.api.routes.farms import _estimate_area_hectares  # one area formula for the whole app

    return _estimate_area_hectares(list(poly.exterior.coords))


def _features_from_geojson(text: str) -> list[tuple[dict, dict | None]]:
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ImportError_(f"Not valid GeoJSON: {exc.msg} (line {exc.lineno})") from exc
    if isinstance(doc, dict) and doc.get("type") == "FeatureCollection":
        feats = doc.get("features") or []
    elif isinstance(doc, dict) and doc.get("type") == "Feature":
        feats = [doc]
    else:
        raise ImportError_("The GeoJSON must be a FeatureCollection of farm boundaries.")
    return [((f or {}).get("properties") or {}, (f or {}).get("geometry")) for f in feats]


def _kml_coords(text: str) -> list[list[float]]:
    out = []
    for tok in text.split():
        parts = tok.split(",")
        if len(parts) >= 2:
            try:
                out.append([float(parts[0]), float(parts[1])])
            except ValueError:
                continue
    return out


def _features_from_kml(text: str) -> list[tuple[dict, dict | None]]:
    head = text[:4096].upper()
    if "<!DOCTYPE" in head or "<!ENTITY" in head:
        raise ImportError_("KML files with a DOCTYPE or entities aren't accepted. Re-export the file.")
    try:
        root = SafeET.fromstring(text)
    except DefusedXmlException as exc:
        raise ImportError_("KML files with a DOCTYPE or entities aren't accepted. Re-export the file.") from exc
    except ET.ParseError as exc:
        raise ImportError_(f"Not valid KML: {exc}") from exc

    def local(tag: str) -> str:
        return tag.rsplit("}", 1)[-1]

    feats = []
    for pm in root.iter():
        if local(pm.tag) != "Placemark":
            continue
        props: dict = {}
        polys = []
        for el in pm.iter():
            t = local(el.tag)
            if t == "name" and "name" not in props and el.text:
                props["name"] = el.text.strip()
            elif t == "Data" and el.get("name"):
                val = next((c.text for c in el if local(c.tag) == "value"), None)
                if val is not None:
                    props[el.get("name")] = val.strip()
            elif t == "SimpleData" and el.get("name"):
                props[el.get("name")] = (el.text or "").strip()
            elif t == "Polygon":
                outer = None
                for b in el.iter():
                    if local(b.tag) == "outerBoundaryIs":
                        coords = next((c for c in b.iter() if local(c.tag) == "coordinates"), None)
                        outer = _kml_coords(coords.text or "") if coords is not None else None
                        break
                if outer:
                    polys.append(outer)
            elif t == "Point":
                coords = next((c for c in el.iter() if local(c.tag) == "coordinates"), None)
                pts = _kml_coords(coords.text or "") if coords is not None else []
                if pts:
                    polys.append(("point", pts[0]))
        if not polys:
            feats.append((props, None))
        elif len(polys) > 1:
            feats.append((props, {"type": "MultiPolygon", "coordinates": [[p] for p in polys if not isinstance(p, tuple)]}))
        elif isinstance(polys[0], tuple):
            feats.append((props, {"type": "Point", "coordinates": polys[0][1]}))
        else:
            feats.append((props, {"type": "Polygon", "coordinates": [polys[0]]}))
    return feats


def parse_plots(filename: str, raw: bytes, existing_plot_codes: set[str]) -> list[Row]:
    text = _decode(raw)
    name = (filename or "").lower()
    stripped = text.lstrip()
    if name.endswith(".kml") or stripped.startswith("<"):
        feats = _features_from_kml(text)
    elif name.endswith((".geojson", ".json")) or stripped.startswith("{"):
        feats = _features_from_geojson(text)
    elif name.endswith((".zip", ".shp", ".kmz")):
        raise ImportError_("Shapefiles and KMZ aren't supported yet. Export to GeoJSON or KML (QGIS: Export > Save Features As).")
    else:
        raise ImportError_("Upload a .geojson or .kml file.")
    if not feats:
        raise ImportError_("No farm boundaries found in the file.")
    if len(feats) > MAX_ROWS:
        raise ImportError_(f"More than {MAX_ROWS:,} boundaries. Split the file into smaller files.")

    rows: list[Row] = []
    seen: set[str] = set()
    good: list[tuple[int, Polygon]] = []
    for i, (props, geom) in enumerate(feats, start=1):
        r = Row(row=i)
        keyed = {_key(k): _clean(v) for k, v in (props or {}).items()}
        pick = lambda f: next((keyed[a] for a in PLOT_PROPS[f] if keyed.get(a)), None)  # noqa: E731
        code, plot_name = pick("external_ref"), pick("name")
        farmer_ref, farmer_name = pick("farmer_ref"), pick("farmer_name")
        if code and code == plot_name:
            plot_name = None
        r.data = {"external_ref": code, "name": plot_name, "farmer_ref": farmer_ref, "farmer_name": farmer_name,
                  "ring": None, "area_hectares": None}
        if code:
            if code in seen:
                r.error(f"Plot code {code} appears more than once in this file")
            elif code in existing_plot_codes:
                r.skip(f"Plot {code} is already in Ala Trace")
            seen.add(code)

        if not geom:
            r.error("No boundary for this plot")
            rows.append(r)
            continue
        gtype = geom.get("type")
        if gtype == "Point":
            r.error("This plot is a single point. Ala Trace needs the boundary: walk or draw it, then import it as a polygon")
            rows.append(r)
            continue
        if gtype == "MultiPolygon":
            parts = geom.get("coordinates") or []
            if len(parts) != 1:
                r.error(f"This plot has {len(parts)} separate parts. Import each part as its own plot")
                rows.append(r)
                continue
            geom = {"type": "Polygon", "coordinates": parts[0]}
        elif gtype != "Polygon":
            r.error(f"Unsupported shape: {gtype}. Plots must be polygons")
            rows.append(r)
            continue
        rings = geom.get("coordinates") or []
        if not rings or len(rings[0]) < 3:
            r.error("The boundary has fewer than 3 corners")
            rows.append(r)
            continue
        if len(rings) > 1:
            r.warn("The boundary has holes; only the outer edge was kept")
        ring = [[float(c[0]), float(c[1])] for c in rings[0] if isinstance(c, (list, tuple)) and len(c) >= 2]
        bad = [c for c in ring if not (-180 <= c[0] <= 180 and -90 <= c[1] <= 90)]
        if bad:
            lon, lat = bad[0]
            if -90 <= lon <= 90 and -180 <= lat <= 180:
                r.error("Coordinates look like latitude and longitude are swapped. GeoJSON needs [longitude, latitude]")
            else:
                r.error(f"Coordinate ({lon}, {lat}) isn't a valid longitude, latitude")
            rows.append(r)
            continue
        if ring[0] != ring[-1]:
            ring.append(ring[0])
        if len(ring) < 4:
            r.error("The boundary has fewer than 3 corners")
            rows.append(r)
            continue
        poly = Polygon(ring)
        if not poly.is_valid:
            why = explain_validity(poly)
            r.error("The boundary crosses itself" if "Self-intersection" in why else f"The boundary isn't a valid shape ({why})")
            rows.append(r)
            continue
        ha = _area_ha(poly)
        if ha < MIN_HA:
            r.error(f"The plot is only {ha * 10_000:.0f} m². Check the boundary was captured correctly")
        elif ha > LARGE_HA:
            r.warn(f"{ha:,.1f} ha is unusually large for a smallholding. Check it's one farm")
        r.data["ring"] = ring
        r.data["area_hectares"] = round(ha, 4)
        if not farmer_ref and not farmer_name:
            r.warn("No farmer named for this plot. You can link one later")
        if r.status != "error":
            good.append((len(rows), poly))
        rows.append(r)

    # plots in the same file that overlap each other
    if len(good) > 1:
        tree = STRtree([p for _, p in good])
        for gi, (ri, poly) in enumerate(good):
            for gj in tree.query(poly):
                gj = int(gj)
                if gj <= gi:
                    continue
                rj, other = good[gj]
                inter = poly.intersection(other).area
                if inter and inter / min(poly.area, other.area) > 0.2:
                    rows[ri].warn(f"Overlaps plot on row {rows[rj].row} in this file")
                    rows[rj].warn(f"Overlaps plot on row {rows[ri].row} in this file")
    return rows


def summary(rows: list[Row]) -> dict:
    return {
        "total": len(rows),
        "ok": sum(1 for r in rows if r.status == "ok"),
        "skip": sum(1 for r in rows if r.status == "skip"),
        "error": sum(1 for r in rows if r.status == "error"),
        "warnings": sum(1 for r in rows if r.status == "ok" and r.messages),
    }


def parse_iso(v: str | None) -> datetime | None:
    return datetime.fromisoformat(v) if v else None


__all__ = ["Row", "ImportError_", "parse_farmers_csv", "parse_plots", "summary", "FARMER_TEMPLATE", "date"]
