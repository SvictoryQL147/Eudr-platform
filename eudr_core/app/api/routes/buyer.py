"""Buyer access: what a connected buyer may see, and their own workspace.

Supplier side (under /shipments): grant a connected buyer one declared
shipment, choose whether documents and producer names are included, and
revoke. Buyer side (under /buyer): their suppliers, the shipments granted to
them, each shipment's frozen evidence, and sending back the DDS reference.

Every buyer read goes through _granted(), which checks, on each request:
the grant belongs to the organisation the buyer is acting for, it isn't
revoked, the link between the companies is still active, and the shipment
still has a live declaration. Any failure is the same 404, so a buyer can't
tell a revoked grant from one that never existed, and never addresses a
supplier's records by their own ids.

Each time a buyer opens a shipment or downloads a file, the supplier's
activity history records it.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth import get_current_user, get_owned
from app.config import Settings, get_settings
from app.database import get_db
from app.models import core as models
from app.api.routes.shares import _open as open_share_link
from app.permissions import require
from app.schemas.organizations import PartnerOut
from app.services import audit
from app.services.buyer_view import allowed_documents, buyer_pack
from app.services.eu_geojson import check_feature_collection, to_eu_upload
from app.services.storage import StorageError, storage_for_key

supplier_router = APIRouter(prefix="/api/v1/shipments", tags=["buyer access"])
router = APIRouter(prefix="/api/v1/buyer", tags=["buyer workspace"])
G = models.ShipmentGrant
REL = models.OrganizationRelationship


# --- Schemas -------------------------------------------------------------------


class GrantCreate(BaseModel):
    buyer_organization_id: str = Field(min_length=1, max_length=64)
    include_documents: bool = True
    show_producer_names: bool = False


class GrantRevoke(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)


class GrantOut(BaseModel):
    id: str
    shipment_id: str
    buyer: PartnerOut
    include_documents: bool
    show_producer_names: bool
    granted_by_name: str
    granted_at: datetime | None = None
    from_link: bool = False
    revoked_at: datetime | None = None
    revoked_by_name: str | None = None
    revoke_reason: str | None = None
    view_count: int = 0
    last_viewed_at: datetime | None = None
    buyer_dds_reference: str | None = None
    buyer_dds_verification_number: str | None = None
    buyer_submitted_at: datetime | None = None
    buyer_submitted_by_name: str | None = None


class BuyerSupplierOut(BaseModel):
    relationship_id: str
    supplier: PartnerOut
    commodities: list[str]
    connected_since: datetime | None = None
    shipment_count: int


class BuyerShipmentOut(BaseModel):
    grant_id: str
    supplier: PartnerOut
    reference: str | None = None
    commodity: str | None = None
    net_mass_kg: float | None = None
    declaration_version: int
    declared_at: datetime | None = None
    granted_at: datetime | None = None
    include_documents: bool
    show_producer_names: bool
    my_dds_reference: str | None = None


class BuyerReference(BaseModel):
    dds_reference: str = Field(min_length=4, max_length=64)
    dds_verification_number: str | None = Field(default=None, max_length=64)


class KeepIn(BaseModel):
    token: str = Field(min_length=10, max_length=100)


# --- Helpers ---------------------------------------------------------------------


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _partner(org: models.Organization) -> PartnerOut:
    return PartnerOut(id=str(org.id), name=org.name, organization_type=org.organization_type,
                      organization_type_label=models.ORGANIZATION_TYPES.get(org.organization_type, org.organization_type),
                      country_code=org.country_code, verification_status=org.verification_status)


def _live_declaration(db: Session, shipment_id) -> models.ShipmentDeclaration | None:
    return (db.query(models.ShipmentDeclaration)
            .filter(models.ShipmentDeclaration.shipment_id == shipment_id,
                    models.ShipmentDeclaration.withdrawn_at.is_(None)).first())


def _active_link(db: Session, supplier_id: str, buyer_id: str) -> REL | None:
    return (db.query(REL).filter(REL.status == "active", REL.supplier_organization_id == str(supplier_id),
                                 REL.buyer_organization_id == str(buyer_id)).first())


def _grant_out(db: Session, g: G) -> GrantOut:
    return GrantOut(
        id=str(g.id), shipment_id=str(g.shipment_id), buyer=_partner(db.get(models.Organization, g.buyer_organization_id)),
        include_documents=g.include_documents, show_producer_names=g.show_producer_names,
        granted_by_name=g.granted_by_name, granted_at=g.granted_at, from_link=g.source_share_id is not None,
        revoked_at=g.revoked_at, revoked_by_name=g.revoked_by_name, revoke_reason=g.revoke_reason,
        view_count=g.view_count or 0, last_viewed_at=g.last_viewed_at,
        buyer_dds_reference=g.buyer_dds_reference, buyer_dds_verification_number=g.buyer_dds_verification_number,
        buyer_submitted_at=g.buyer_submitted_at, buyer_submitted_by_name=g.buyer_submitted_by_name,
    )


def revoke_grant(db: Session, g: G, by_name: str, reason: str) -> None:
    if g.revoked_at is None:
        g.revoked_at = _now()
        g.revoked_by_name = by_name
        g.revoke_reason = reason


def revoke_for_relationship(db: Session, rel: REL, by_name: str, reason: str) -> int:
    """Called when a link ends: every live grant under it stops at once."""
    rows = db.query(G).filter(G.relationship_id == str(rel.id), G.revoked_at.is_(None)).all()
    for g in rows:
        revoke_grant(db, g, by_name, reason)
    return len(rows)


_GONE = HTTPException(status_code=404, detail="This shipment isn't shared with your company")


def _granted(db: Session, grant_id: str, user) -> tuple[G, models.ShipmentDeclaration]:
    try:
        g = db.get(G, grant_id)
    except Exception:
        g = None
    if g is None or str(g.buyer_organization_id) != str(user.organization_id) or g.revoked_at is not None:
        raise _GONE
    rel = db.get(REL, g.relationship_id)
    if rel is None or rel.status != "active":
        raise _GONE
    declaration = _live_declaration(db, g.shipment_id)
    if declaration is None:
        raise _GONE
    return g, declaration


def _record_view(db: Session, g: G, user, action: str, summary: str) -> None:
    """Into the supplier's history, attributed to the buyer company."""
    buyer = db.get(models.Organization, g.buyer_organization_id)
    audit.record(db, action, f"{buyer.name}: {summary}", actor=user, entity_type="shipment",
                 entity_id=str(g.shipment_id), organization_id=str(g.supplier_organization_id))


# --- Supplier side ---------------------------------------------------------------


@supplier_router.get("/{shipment_id}/grants", response_model=list[GrantOut])
def list_grants(shipment_id: str, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    get_owned(db, models.Shipment, shipment_id, user, "Shipment")
    rows = db.query(G).filter(G.shipment_id == shipment_id).order_by(G.granted_at.desc()).all()
    return [_grant_out(db, g) for g in rows]


@supplier_router.post("/{shipment_id}/grants", response_model=GrantOut, status_code=status.HTTP_201_CREATED)
def create_grant(shipment_id: str, payload: GrantCreate, user: models.User = Depends(require("compliance.review")),
                 db: Session = Depends(get_db)):
    """Share one declared shipment with a connected buyer."""
    shipment = get_owned(db, models.Shipment, shipment_id, user, "Shipment")
    if _live_declaration(db, shipment_id) is None:
        raise HTTPException(status_code=422, detail="Declare the shipment first: buyers only see the frozen, declared evidence.")
    rel = _active_link(db, user.organization_id, payload.buyer_organization_id.strip())
    if rel is None:
        raise HTTPException(status_code=404, detail="That company isn't connected to you as a buyer")
    if db.query(G.id).filter(G.shipment_id == shipment_id, G.buyer_organization_id == rel.buyer_organization_id,
                             G.revoked_at.is_(None)).first():
        raise HTTPException(status_code=409, detail="This buyer can already see this shipment")
    g = G(supplier_organization_id=str(user.organization_id), buyer_organization_id=str(rel.buyer_organization_id),
          relationship_id=str(rel.id), shipment_id=str(shipment.id), include_documents=payload.include_documents,
          show_producer_names=payload.show_producer_names, granted_by_name=user.name)
    db.add(g)
    db.flush()
    buyer = db.get(models.Organization, rel.buyer_organization_id)
    audit.record(db, "shipment.shared_with_buyer", f"Shared {shipment.reference} with {buyer.name}", actor=user,
                 entity_type="shipment", entity_id=str(shipment.id))
    db.commit()
    db.refresh(g)
    return _grant_out(db, g)


@supplier_router.post("/{shipment_id}/grants/{grant_id}/revoke", response_model=GrantOut)
def revoke(shipment_id: str, grant_id: str, payload: GrantRevoke,
           user: models.User = Depends(require("compliance.review")), db: Session = Depends(get_db)):
    shipment = get_owned(db, models.Shipment, shipment_id, user, "Shipment")
    try:
        g = db.get(G, grant_id)
    except Exception:
        g = None
    if g is None or str(g.shipment_id) != str(shipment.id):
        raise HTTPException(status_code=404, detail="Grant not found")
    if g.revoked_at is not None:
        raise HTTPException(status_code=409, detail="Already withdrawn")
    revoke_grant(db, g, user.name, payload.reason.strip())
    buyer = db.get(models.Organization, g.buyer_organization_id)
    audit.record(db, "shipment.unshared_with_buyer", f"Stopped sharing {shipment.reference} with {buyer.name}",
                 actor=user, entity_type="shipment", entity_id=str(shipment.id))
    db.commit()
    db.refresh(g)
    return _grant_out(db, g)


# --- Buyer side ------------------------------------------------------------------


@router.get("/suppliers", response_model=list[BuyerSupplierOut])
def my_suppliers(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    org_id = str(user.organization_id)
    rels = db.query(REL).filter(REL.status == "active", REL.buyer_organization_id == org_id).all()
    out = []
    for r in rels:
        count = db.query(G.id).filter(G.relationship_id == str(r.id), G.revoked_at.is_(None)).count()
        out.append(BuyerSupplierOut(relationship_id=str(r.id),
                                    supplier=_partner(db.get(models.Organization, r.supplier_organization_id)),
                                    commodities=list(r.commodities or []), connected_since=r.responded_at,
                                    shipment_count=count))
    return sorted(out, key=lambda s: s.supplier.name.lower())


@router.get("/shipments", response_model=list[BuyerShipmentOut])
def my_shipments(supplier_id: str | None = None, user: models.User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    org_id = str(user.organization_id)
    q = (db.query(G, REL).join(REL, REL.id == G.relationship_id)
         .filter(G.buyer_organization_id == org_id, G.revoked_at.is_(None), REL.status == "active"))
    if supplier_id:
        q = q.filter(G.supplier_organization_id == supplier_id)
    out = []
    for g, _ in q.order_by(G.granted_at.desc()).all():
        d = _live_declaration(db, g.shipment_id)
        if d is None:
            continue
        s = (d.evidence_pack or {}).get("shipment") or {}
        out.append(BuyerShipmentOut(
            grant_id=str(g.id), supplier=_partner(db.get(models.Organization, g.supplier_organization_id)),
            reference=s.get("reference"), commodity=s.get("commodity"), net_mass_kg=s.get("net_mass_kg"),
            declaration_version=d.version, declared_at=d.declared_at, granted_at=g.granted_at,
            include_documents=g.include_documents, show_producer_names=g.show_producer_names,
            my_dds_reference=g.buyer_dds_reference))
    return out


@router.get("/shipments/{grant_id}")
def shipment_detail(grant_id: str, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    g, d = _granted(db, grant_id, user)
    pack, geo = buyer_pack(d.evidence_pack, d.geojson, g.show_producer_names, g.include_documents)
    g.view_count = (g.view_count or 0) + 1
    g.last_viewed_at = _now()
    ref = (pack.get("shipment") or {}).get("reference") or "a shipment"
    _record_view(db, g, user, "buyer.viewed_shipment", f"opened {ref}")
    db.commit()
    supplier = db.get(models.Organization, g.supplier_organization_id)
    pack["declaration"] = {
        "version": d.version,
        "declared_at": d.declared_at.isoformat() if d.declared_at else None,
        "declared_by": d.declared_by_name,
        "note": "Frozen copy: the evidence exactly as it stood when the shipment was declared.",
    }
    pack["geolocation"] = geo
    return {
        "grant_id": str(g.id),
        "supplier": _partner(supplier).model_dump(),
        "declaration": {"version": d.version, "declared_at": d.declared_at, "declared_by": d.declared_by_name,
                        "readiness_score": d.readiness_score},
        "my_reply": {"dds_reference": g.buyer_dds_reference,
                     "dds_verification_number": g.buyer_dds_verification_number,
                     "submitted_at": g.buyer_submitted_at, "submitted_by": g.buyer_submitted_by_name},
        "eu_geojson_check": check_feature_collection(to_eu_upload(geo)).to_dict(),
        "evidence_pack": pack,
    }


@router.get("/shipments/{grant_id}/geolocation.geojson")
def shipment_geojson(grant_id: str, format: str = "eu", user: models.User = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    g, d = _granted(db, grant_id, user)
    pack, geo = buyer_pack(d.evidence_pack, d.geojson, g.show_producer_names, g.include_documents)
    out = to_eu_upload(geo) if format != "full" else geo
    ref = (pack.get("shipment") or {}).get("reference") or str(g.id)[:8]
    name = "".join(c for c in str(ref) if c.isalnum() or c in "-_") or "shipment"
    _record_view(db, g, user, "buyer.downloaded", f"downloaded the plot GeoJSON for {ref}")
    db.commit()
    return Response(content=json.dumps(out, indent=2), media_type="application/geo+json",
                    headers={"Content-Disposition": f'attachment; filename="{name}_{"eu_upload" if format != "full" else "plots"}.geojson"',
                             "Cache-Control": "private, no-store"})


@router.get("/shipments/{grant_id}/documents/{document_id}")
def shipment_document(grant_id: str, document_id: str, user: models.User = Depends(get_current_user),
                      db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    """A file listed in the frozen pack, if the supplier included documents.
    Farmer-linked files stay hidden while producer names are hidden."""
    g, d = _granted(db, grant_id, user)
    allowed = {str(x.get("id")) for x in allowed_documents(d.evidence_pack or {}, g.show_producer_names, g.include_documents)}
    if document_id not in allowed:
        raise HTTPException(status_code=404, detail="Document not found")
    doc = db.get(models.Document, document_id)
    if doc is None or str(doc.organization_id) != str(g.supplier_organization_id):
        raise HTTPException(status_code=404, detail="Document not found")
    found = storage_for_key(doc.object_key, settings)
    if found is None or not found[1].startswith(f"{doc.organization_id}/"):
        raise HTTPException(status_code=404, detail="This document has no uploaded file")
    storage, key = found
    try:
        data = storage.get(key)
    except StorageError:
        raise HTTPException(status_code=404, detail="File missing from storage")
    filename = (doc.original_filename or Path(key).name).replace('"', "")
    _record_view(db, g, user, "buyer.downloaded", f"downloaded {filename}")
    db.commit()
    return Response(data, media_type=doc.content_type or "application/octet-stream",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "private, no-store"})


@router.post("/shipments/{grant_id}/reference")
def send_reference(grant_id: str, payload: BuyerReference, user: models.User = Depends(require("compliance.review")),
                   db: Session = Depends(get_db)):
    """The DDS reference (and verification number) the EU Information System
    gave the buyer. The supplier sees it on the shipment. Ala Trace doesn't
    file or check anything with the EU."""
    g, _ = _granted(db, grant_id, user)
    g.buyer_dds_reference = payload.dds_reference.strip()
    g.buyer_dds_verification_number = (payload.dds_verification_number or "").strip() or None
    g.buyer_submitted_at = _now()
    g.buyer_submitted_by_name = user.name
    _record_view(db, g, user, "buyer.sent_dds_reference", f"sent DDS reference {g.buyer_dds_reference}")
    db.commit()
    return {"ok": True, "dds_reference": g.buyer_dds_reference}


@router.post("/keep", response_model=BuyerShipmentOut, status_code=status.HTTP_201_CREATED)
def keep_supplier(payload: KeepIn, user: models.User = Depends(require("organization.manage")),
                  db: Session = Depends(get_db)):
    """A buyer who opened a supplier's private link keeps that supplier: the
    companies become connected and the linked shipment is granted to the
    buyer's organisation. The supplier chose to share that shipment by
    sending the link, and can end the connection at any time."""
    # The same checks the public link page uses: valid, unexpired, unrevoked, declared.
    share, declaration = open_share_link(db, payload.token.strip())
    me = str(user.organization_id)
    supplier_id = str(share.organization_id)
    if me == supplier_id:
        raise HTTPException(status_code=422, detail="This is your own company's link. Switch to the buying company first.")
    rel = _active_link(db, supplier_id, me)
    new_link = rel is None
    if rel is None:
        rel = REL(supplier_organization_id=supplier_id, buyer_organization_id=me, inviter_organization_id=me,
                  invitee_side="supplier", invite_email=user.email.lower(), invite_token_hash=None,
                  commodities=[(declaration.evidence_pack.get("shipment") or {}).get("commodity") or "cocoa"],
                  message="Kept from a shipment link", status="active", invited_by_user_id=str(user.id),
                  invited_by_name=user.name, responded_at=_now(), responded_by_name=user.name)
        db.add(rel)
        db.flush()
    g = db.query(G).filter(G.shipment_id == share.shipment_id, G.buyer_organization_id == me,
                           G.revoked_at.is_(None)).first()
    if g is None:
        g = G(supplier_organization_id=supplier_id, buyer_organization_id=me, relationship_id=str(rel.id),
              shipment_id=str(share.shipment_id), include_documents=True, show_producer_names=False,
              source_share_id=str(share.id), granted_by_name=f"{share.created_by_name or 'Supplier'} (link)")
        db.add(g)
        db.flush()
    buyer = db.get(models.Organization, me)
    supplier = db.get(models.Organization, supplier_id)
    ref = (declaration.evidence_pack.get("shipment") or {}).get("reference") or "a shipment"
    if new_link:
        for org_id, summary in ((supplier_id, f"{buyer.name} kept your link for {ref} and is now connected as your buyer"),
                                (me, f"Connected with {supplier.name} (supplier) from their link for {ref}")):
            audit.record(db, "relationship.accepted", summary, actor=user, entity_type="relationship",
                         entity_id=str(rel.id), organization_id=org_id)
    else:
        audit.record(db, "shipment.kept_by_buyer", f"{buyer.name} added {ref} to their account from your link",
                     actor=user, entity_type="shipment", entity_id=str(share.shipment_id), organization_id=supplier_id)
    db.commit()
    s = declaration.evidence_pack.get("shipment") or {}
    return BuyerShipmentOut(grant_id=str(g.id), supplier=_partner(supplier), reference=s.get("reference"),
                            commodity=s.get("commodity"), net_mass_kg=s.get("net_mass_kg"),
                            declaration_version=declaration.version, declared_at=declaration.declared_at,
                            granted_at=g.granted_at, include_documents=g.include_documents,
                            show_producer_names=g.show_producer_names, my_dds_reference=g.buyer_dds_reference)
