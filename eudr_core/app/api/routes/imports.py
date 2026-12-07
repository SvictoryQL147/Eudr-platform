"""Bulk import: farmers from a CSV, farm boundaries from GeoJSON or KML.

POST with ?commit=false (the default) to preview: every row comes back
with ok / skip / error and its messages, and nothing is saved. POST the
same file with ?commit=true to save the rows that passed, all in one
transaction. See services/imports.py."""
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import PlainTextResponse
from geoalchemy2.shape import from_shape
from shapely.geometry import Polygon
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import core as models
from app.permissions import writes_require
from app.services import audit
from app.services.imports import (
    FARMER_TEMPLATE, MAX_BYTES, ImportError_, parse_farmers_csv, parse_iso, parse_plots, summary,
)

router = APIRouter(prefix="/api/v1/imports", tags=["imports"], dependencies=[writes_require("records.write")])


async def _read(file: UploadFile) -> bytes:
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="The file is larger than 10 MB. Split it into smaller files.")
    if not data.strip():
        raise HTTPException(status_code=422, detail="The file is empty")
    return data


def _rows_out(rows) -> list[dict]:
    return [{"row": r.row, "status": r.status, "messages": r.messages,
             "data": {k: v for k, v in r.data.items() if k != "ring"}} for r in rows]


@router.get("/farmers/template.csv", response_class=PlainTextResponse)
def farmers_template():
    return PlainTextResponse(FARMER_TEMPLATE, media_type="text/csv",
                             headers={"Content-Disposition": 'attachment; filename="ala-trace-farmers-template.csv"'})


@router.post("/farmers")
async def import_farmers(file: UploadFile = File(...), commit: bool = Query(default=False),
                         user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    raw = await _read(file)
    existing = {c for (c,) in db.query(models.Farmer.external_ref)
                .filter(models.Farmer.organization_id == user.organization_id, models.Farmer.external_ref.isnot(None))}
    try:
        rows = parse_farmers_csv(raw, existing)
    except ImportError_ as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    out = {"summary": summary(rows), "rows": _rows_out(rows), "imported": 0}
    if not commit:
        return out
    ok = [r for r in rows if r.status == "ok"]
    for r in ok:
        d = dict(r.data)
        db.add(models.Farmer(
            organization_id=user.organization_id,
            external_ref=d["external_ref"],
            full_name=d["full_name"],
            phone_number=d["phone_number"],
            national_id_number=d["national_id_number"],
            community=d["community"],
            state=d["state"],
            consent_method=d["consent_method"],
            consent_given_at=parse_iso(d["consent_given_at"]),
            consent_recorded_by_name=f"{user.name} (import)" if d["consent_method"] else None,
        ))
    audit.record(db, "import.farmers", f"Imported {len(ok):,} farmer(s) from {file.filename or 'a CSV file'}",
                 actor=user, entity_type="organization", entity_id=str(user.organization_id))
    db.commit()
    out["imported"] = len(ok)
    return out


def _overlaps(db: Session, org_id: str, ring: list[list[float]]) -> list[str]:
    """Existing farms that share more than 20% of the smaller plot's area."""
    wkt = Polygon(ring).wkt
    q = text(
        """
        SELECT COALESCE(f.name, f.external_ref, LEFT(f.id::text, 8))
        FROM farms f
        WHERE f.organization_id = :org AND f.polygon IS NOT NULL
          AND ST_Intersects(f.polygon, ST_GeomFromText(:wkt, 4326))
          AND ST_Area(ST_Intersection(f.polygon, ST_GeomFromText(:wkt, 4326)))
              > 0.2 * LEAST(ST_Area(f.polygon), ST_Area(ST_GeomFromText(:wkt, 4326)))
        LIMIT 3
        """
    )
    return [r[0] for r in db.execute(q, {"org": org_id, "wkt": wkt})]


@router.post("/plots")
async def import_plots(file: UploadFile = File(...), commit: bool = Query(default=False),
                       user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    raw = await _read(file)
    org = user.organization_id
    plot_codes = {c for (c,) in db.query(models.Farm.external_ref)
                  .filter(models.Farm.organization_id == org, models.Farm.external_ref.isnot(None))}
    try:
        rows = parse_plots(file.filename or "", raw, plot_codes)
    except ImportError_ as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    by_code = {c: i for (c, i) in db.query(models.Farmer.external_ref, models.Farmer.id)
               .filter(models.Farmer.organization_id == org, models.Farmer.external_ref.isnot(None))}
    names: dict[str, list[str]] = {}
    for fid, fname in db.query(models.Farmer.id, models.Farmer.full_name).filter(
            models.Farmer.organization_id == org, models.Farmer.anonymised_at.is_(None)):
        names.setdefault((fname or "").strip().lower(), []).append(fid)

    new_farmers: dict[str, str] = {}  # key -> "new" marker in preview
    for r in rows:
        if r.status == "error":
            continue
        ref, nm = r.data["farmer_ref"], r.data["farmer_name"]
        r.data["farmer_id"] = None
        if ref and ref in by_code:
            r.data["farmer_id"] = by_code[ref]
        elif nm and len(names.get(nm.strip().lower(), [])) == 1 and not ref:
            r.data["farmer_id"] = names[nm.strip().lower()][0]
            r.warn(f"Linked to existing farmer {nm} by name")
        elif nm and len(names.get(nm.strip().lower(), [])) > 1 and not ref:
            r.warn(f"More than one farmer is called {nm}. Add a farmer code to link the right one; a new farmer will be created")
            new_farmers[nm.strip().lower()] = nm
        elif nm or ref:
            key = ref or nm.strip().lower()
            if key not in new_farmers:
                new_farmers[key] = nm or ref
            r.warn(f"New farmer {nm or ref} will be created")
        if r.status == "ok":
            hits = _overlaps(db, org, r.data["ring"])
            if hits:
                r.warn(f"Overlaps existing farm {', '.join(hits)}")

    out = {"summary": summary(rows), "rows": _rows_out(rows), "imported": 0, "farmers_created": 0}
    if not commit:
        return out

    created_farmers: dict[str, str] = {}
    imported = 0
    for r in rows:
        if r.status != "ok":
            continue
        d = r.data
        farmer_id = d.get("farmer_id")
        if not farmer_id and (d["farmer_ref"] or d["farmer_name"]):
            key = d["farmer_ref"] or d["farmer_name"].strip().lower()
            if key not in created_farmers:
                f = models.Farmer(organization_id=org, full_name=(d["farmer_name"] or d["farmer_ref"])[:255],
                                  external_ref=d["farmer_ref"])
                db.add(f)
                db.flush()
                created_farmers[key] = f.id
            farmer_id = created_farmers[key]
        db.add(models.Farm(
            organization_id=org,
            farmer_id=farmer_id,
            name=d["name"],
            external_ref=d["external_ref"],
            polygon=from_shape(Polygon(d["ring"]), srid=4326),
            area_hectares=d["area_hectares"],
        ))
        imported += 1
    audit.record(db, "import.plots",
                 f"Imported {imported:,} farm boundar{'y' if imported == 1 else 'ies'} from {file.filename or 'a file'}"
                 + (f" and created {len(created_farmers):,} farmer(s)" if created_farmers else ""),
                 actor=user, entity_type="organization", entity_id=str(org))
    db.commit()
    out["imported"] = imported
    out["farmers_created"] = len(created_farmers)
    return out

