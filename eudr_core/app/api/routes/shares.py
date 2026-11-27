"""
Buyer share links: let the EU importer open a declared shipment's frozen
evidence without an Ala Trace account, and send back the DDS reference
number the EU Information System gave them.

  * Only declared shipments can be shared, and the buyer sees the frozen
    copy made at declaration, never live data.
  * The link carries a random 256-bit token. Only its SHA-256 is stored,
    so the database alone can't be used to open a link. The full link is
    shown once, when it is made.
  * Links expire (90 days by default), can be revoked, and stop working as
    soon as the declaration is withdrawn.
  * The shared pack has no national ID numbers or phone numbers (the
    evidence pack never includes them).
"""
import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.auth import get_current_user, get_owned
from app.config import get_settings
from app.database import get_db
from app.models import core as models
from app.permissions import require, writes_require
from app.schemas.core import BuyerReferenceIn, ShareCreate, ShareOut
from app.services.eu_geojson import check_feature_collection, to_eu_upload

router = APIRouter(prefix="/api/v1/shipments", tags=["sharing"], dependencies=[writes_require("compliance.review")])
public_router = APIRouter(prefix="/api/v1/public/shares", tags=["sharing (public)"])


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _live_declaration(db: Session, shipment_id) -> models.ShipmentDeclaration | None:
    return (
        db.query(models.ShipmentDeclaration)
        .filter(models.ShipmentDeclaration.shipment_id == shipment_id, models.ShipmentDeclaration.withdrawn_at.is_(None))
        .first()
    )


@router.get("/{shipment_id}/shares", response_model=list[ShareOut])
def list_shares(shipment_id: str, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    get_owned(db, models.Shipment, shipment_id, user, "Shipment")
    return (
        db.query(models.ShipmentShare)
        .filter(models.ShipmentShare.shipment_id == shipment_id)
        .order_by(models.ShipmentShare.created_at.desc())
        .all()
    )


@router.post("/{shipment_id}/shares", response_model=ShareOut, status_code=status.HTTP_201_CREATED)
def create_share(
    shipment_id: str,
    payload: ShareCreate,
    user: models.User = Depends(require("compliance.review")),
    db: Session = Depends(get_db),
):
    """Make a private link for a buyer. The link is in the response once;
    copy it then."""
    shipment = get_owned(db, models.Shipment, shipment_id, user, "Shipment")
    declaration = _live_declaration(db, shipment_id)
    if declaration is None:
        raise HTTPException(status_code=422, detail="Declare the shipment first: buyers only see the frozen, declared evidence.")
    token = secrets.token_urlsafe(32)
    share = models.ShipmentShare(
        organization_id=shipment.organization_id,
        shipment_id=shipment_id,
        declaration_id=declaration.id,
        token_hash=_hash(token),
        recipient_name=payload.recipient_name.strip(),
        recipient_email=(payload.recipient_email or "").strip().lower() or None,
        created_by_name=user.name,
        expires_at=datetime.now(timezone.utc) + timedelta(days=payload.expires_in_days),
        view_count=0,
    )
    db.add(share)
    db.commit()
    db.refresh(share)
    out = ShareOut.model_validate(share)
    out.url = f"{get_settings().app_url.rstrip('/')}/share/{token}"
    return out


@router.post("/{shipment_id}/shares/{share_id}/revoke", response_model=ShareOut)
def revoke_share(
    shipment_id: str,
    share_id: str,
    user: models.User = Depends(require("compliance.review")),
    db: Session = Depends(get_db),
):
    get_owned(db, models.Shipment, shipment_id, user, "Shipment")
    share = db.get(models.ShipmentShare, share_id)
    if share is None or str(share.shipment_id) != str(shipment_id):
        raise HTTPException(status_code=404, detail="Link not found")
    if share.revoked_at is None:
        share.revoked_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(share)
    return share


# --- Public (the buyer, no account) ---------------------------------------


def _open(db: Session, token: str) -> tuple[models.ShipmentShare, models.ShipmentDeclaration]:
    """The share and its declaration, or one 404 for every failure, so the
    response never says whether a link once existed."""
    gone = HTTPException(status_code=404, detail="This link isn't valid. It may have expired or been withdrawn; ask the exporter for a new one.")
    if not token or len(token) > 100:
        raise gone
    share = db.query(models.ShipmentShare).filter(models.ShipmentShare.token_hash == _hash(token)).first()
    if share is None or share.revoked_at is not None:
        raise gone
    expires = share.expires_at if share.expires_at.tzinfo else share.expires_at.replace(tzinfo=timezone.utc)
    if expires < datetime.now(timezone.utc):
        raise gone
    declaration = db.get(models.ShipmentDeclaration, share.declaration_id)
    if declaration is None or declaration.withdrawn_at is not None:
        raise gone
    return share, declaration


def _no_index(response: Response) -> None:
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    response.headers["Referrer-Policy"] = "no-referrer"


@public_router.get("/{token}")
def view_share(token: str, response: Response, db: Session = Depends(get_db)):
    share, declaration = _open(db, token)
    _no_index(response)
    share.view_count = (share.view_count or 0) + 1
    share.last_viewed_at = datetime.now(timezone.utc)
    db.commit()
    pack = declaration.evidence_pack
    upload = to_eu_upload(declaration.geojson)
    org = db.get(models.Organization, share.organization_id)
    return {
        "recipient_name": share.recipient_name,
        "exporter": org.name if org else None,
        "expires_at": share.expires_at,
        "declaration": {
            "version": declaration.version,
            "declared_at": declaration.declared_at,
            "declared_by": declaration.declared_by_name,
            "readiness_score": declaration.readiness_score,
            "dds_reference": declaration.dds_reference,
        },
        "buyer_reply": {
            "company": share.buyer_company,
            "dds_reference": share.buyer_dds_reference,
            "dds_verification_number": share.buyer_dds_verification_number,
            "submitted_at": share.buyer_submitted_at,
        },
        "eu_geojson_check": check_feature_collection(upload).to_dict(),
        # Same shape the exporter's own frozen pack has, so it reads as declared
        "evidence_pack": {
            **pack,
            "declaration": {
                "version": declaration.version,
                "declared_at": declaration.declared_at.isoformat() if declaration.declared_at else None,
                "declared_by": declaration.declared_by_name,
                "dds_reference": declaration.dds_reference,
                "dds_verification_number": declaration.dds_verification_number,
                "note": "Frozen copy: the evidence exactly as it stood when the shipment was declared.",
            },
        },
    }


@public_router.get("/{token}/geolocation.geojson")
def share_geojson(token: str, format: str = "eu", db: Session = Depends(get_db)):
    share, declaration = _open(db, token)
    geo = to_eu_upload(declaration.geojson) if format != "full" else declaration.geojson
    ref = (declaration.evidence_pack.get("shipment") or {}).get("reference") or str(share.shipment_id)[:8]
    name = "".join(c for c in str(ref) if c.isalnum() or c in "-_") or "shipment"
    return Response(
        content=json.dumps(geo, indent=2),
        media_type="application/geo+json",
        headers={
            "Content-Disposition": f'attachment; filename="{name}_{"eu_upload" if format != "full" else "plots"}.geojson"',
            "X-Robots-Tag": "noindex, nofollow",
            "Referrer-Policy": "no-referrer",
        },
    )


@public_router.post("/{token}/reference")
def submit_reference(token: str, payload: BuyerReferenceIn, request: Request, db: Session = Depends(get_db)):
    """The buyer sends back the DDS reference (and verification number) from
    the EU Information System. The exporter sees it on the shipment."""
    share, declaration = _open(db, token)
    db.info["actor_label"] = f"Buyer ({payload.company.strip()[:80]})"
    share.buyer_company = payload.company.strip()
    share.buyer_dds_reference = payload.dds_reference.strip()
    share.buyer_dds_verification_number = (payload.dds_verification_number or "").strip() or None
    share.buyer_submitted_at = datetime.now(timezone.utc)
    db.commit()
    return {"ok": True, "message": "Thank you. The exporter can now see your DDS reference."}
