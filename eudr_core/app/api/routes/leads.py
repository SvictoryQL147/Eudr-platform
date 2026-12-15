"""
Public "free shipment check" form on the website.

No account and no database row: the request is emailed to the team
(EUDR_LEADS_EMAIL) with any plot file attached, and the reply goes straight
to the person who asked. Guarded by a hidden honeypot field, a per-IP limit
and the same upload size cap as documents.
"""
import base64
import re
import time
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status

from app.auth import client_ip
from app.config import Settings, get_settings
from app.services import email

router = APIRouter(prefix="/api/leads", tags=["leads"])

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
CROPS = {"cocoa", "rubber", "palm oil", "other"}
FILE_TYPES = {".geojson", ".json", ".kml", ".kmz", ".gpx", ".csv", ".xlsx", ".xls", ".zip", ".shp", ".pdf"}
PER_IP_PER_HOUR = 5
_recent: dict[str, deque] = defaultdict(deque)


def _allowed(ip: str | None) -> bool:
    key = ip or "unknown"
    now = time.monotonic()
    q = _recent[key]
    while q and now - q[0] > 3600:
        q.popleft()
    if len(q) >= PER_IP_PER_HOUR:
        return False
    q.append(now)
    return True


def _clean(value: str | None, limit: int) -> str:
    return re.sub(r"\s+", " ", (value or "")).strip()[:limit]


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def request_check(
    request: Request,
    name: str = Form(...),
    email_addr: str = Form(..., alias="email"),
    company: str = Form(...),
    consent: bool = Form(...),
    crop: str = Form("cocoa"),
    kg: str = Form(""),
    phone: str = Form(""),
    website: str = Form(""),  # honeypot: people never see or fill this
    file: UploadFile | None = File(None),
    settings: Settings = Depends(get_settings),
):
    lead = {"name": _clean(name, 120), "email": _clean(email_addr, 200).lower(), "company": _clean(company, 160),
            "crop": _clean(crop, 20).lower(), "kg": _clean(kg, 20), "phone": _clean(phone, 40)}
    problems = {}
    if len(lead["name"]) < 2:
        problems["name"] = "Enter your full name"
    if not EMAIL_RE.match(lead["email"]):
        problems["email"] = "Enter a full work email, like you@company.com"
    if len(lead["company"]) < 2:
        problems["company"] = "Enter your company or cooperative name"
    if not consent:
        problems["consent"] = "Tick this so we can contact you about your check"
    if lead["crop"] not in CROPS:
        lead["crop"] = "other"
    if problems:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"fields": problems})

    if website:  # a bot filled the hidden field: look successful, send nothing
        return {"detail": "Request received"}
    if not _allowed(client_ip(request)):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            detail="Too many requests from this connection. Try again in an hour, or email us.")

    attachment = None
    if file is not None and file.filename:
        fname = re.sub(r"[^A-Za-z0-9._ -]", "_", file.filename)[:120]
        ext = ("." + fname.rsplit(".", 1)[-1].lower()) if "." in fname else ""
        if ext not in FILE_TYPES:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                                detail={"fields": {"file": "Use a GeoJSON, KML, GPX, CSV, Excel, ZIP or PDF file"}})
        data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
        if len(data) > settings.max_upload_mb * 1024 * 1024:
            raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                                detail={"fields": {"file": f"Files can be up to {settings.max_upload_mb} MB"}})
        if data:
            attachment = {"filename": fname, "content": base64.b64encode(data).decode()}

    if not email.send_lead(settings, lead, attachment):
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                            detail="We could not send your request just now. Try again, or email us directly.")
    return {"detail": "Request received"}
