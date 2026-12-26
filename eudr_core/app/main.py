import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.routes.audit import router as audit_router
from app.api.routes.auth import router as auth_router
from app.api.routes.auth import users_router
from app.api.routes.batches import router as batches_router
from app.api.routes.compliance import router as compliance_router
from app.api.routes.dashboard import router as dashboard_router
from app.api.routes.dds import router as dds_router
from app.api.routes.relationships import router as relationships_router
from app.api.routes.custody import router as custody_router
from app.api.routes.buyer import router as buyer_router, supplier_router as grants_router
from app.api.routes.documents import router as documents_router
from app.api.routes.farmers import router as farmers_router
from app.api.routes.farms import router as farms_router
from app.api.routes.harvests import collections_router, harvests_router
from app.api.routes.imports import router as imports_router
from app.api.routes.leads import router as leads_router
from app.api.routes.screening import router as screening_router
from app.api.routes.walks import router as walks_router
from app.api.routes.shares import public_router as shares_public_router
from app.api.routes.shares import router as shares_router
from app.api.routes.shipments import router as shipments_router
from app.api.routes.sync import router as sync_router
from app.config import get_settings
from app.database import SessionLocal
from app.services import audit as _audit  # noqa: F401  (registers the audit hook)

settings = get_settings()
log = logging.getLogger("ala")

if settings.sentry_dsn:
    import sentry_sdk

    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment=settings.environment,
        traces_sample_rate=0.1,
        send_default_pii=False,  # never ship emails, cookies or bodies to Sentry
    )

if settings.environment == "production" and (settings.jwt_secret.startswith("dev-only") or len(settings.jwt_secret) < 32):
    # Anyone who knows the default secret could sign in as any user. Refuse to start.
    raise RuntimeError("EUDR_JWT_SECRET is missing, too short or still the development default. "
                       "Set it to a long random value (40+ characters) before running in production.")
if settings.environment == "production" and settings.email_backend == "console":
    log.warning("EUDR_EMAIL_BACKEND is 'console': password-reset and invitation emails are NOT being sent. "
                "Set EUDR_EMAIL_BACKEND=resend and EUDR_RESEND_API_KEY.")

app = FastAPI(
    title=f"{settings.app_name} API",
    description=(
        "EUDR traceability and compliance for commodity exporters: farmers, farm polygons, "
        "deforestation screening, batches, shipments, a 22-rule readiness engine, declarations, WalkProof boundary walks and evidence packs. "
        "Sign in at /api/v1/auth/login. Browsers get an httpOnly cookie; scripts can send the returned "
        "access_token as a Bearer header."
    ),
    version="0.3.0",
    # In production the interactive docs are off: they'd show anyone a map of
    # every endpoint. Set EUDR_PUBLIC_API_DOCS=true to publish them anyway.
    docs_url=None if settings.environment == "production" and not settings.public_api_docs else "/docs",
    redoc_url=None,
    openapi_url=None if settings.environment == "production" and not settings.public_api_docs else "/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Requested-With"],
    expose_headers=["Content-Disposition"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    h = response.headers
    h.setdefault("X-Content-Type-Options", "nosniff")
    h.setdefault("X-Frame-Options", "DENY")
    h.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    h.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(self)")
    if request.url.path.startswith("/api/"):
        h.setdefault("Cache-Control", "no-store")
    if settings.app_url.startswith("https://"):
        h.setdefault("Strict-Transport-Security", "max-age=63072000; includeSubDomains")
    return response


for router in (
    auth_router,
    users_router,
    audit_router,
    dashboard_router,
    farmers_router,
    farms_router,
    harvests_router,
    collections_router,
    batches_router,
    shipments_router,
    documents_router,
    compliance_router,
    screening_router,
    walks_router,
    shares_router,
    shares_public_router,
    imports_router,
    sync_router,
    leads_router,
    dds_router,
    relationships_router,
    buyer_router,
    grants_router,
    custody_router,
):
    app.include_router(router)


@app.get("/health")
def health():
    """Liveness: the function is up."""
    return {"status": "ok"}


@app.get("/health/ready")
def ready():
    """Readiness: the database answers. Point your uptime monitor here."""
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse({"status": "error", "database": "unreachable"}, status_code=503)
    return {"status": "ok", "database": "ok", "storage": settings.storage_backend,
            "email": settings.email_backend, "screening": settings.screening_provider}
