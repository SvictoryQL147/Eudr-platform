"""
Implements the strategy doc's section 11 minimum viable core:

    Organization -> User -> Role
    Farmer -> Identity/Profile -> Documents
    Farm/Plot -> Polygon -> Area -> Location metadata
    Harvest -> Quantity -> Date -> Farm
    Collection Event -> Farmer/Farm -> Weight -> Quality -> Agent
    Batch/Lot -> Inputs -> Transformations -> Outputs
    Shipment -> Batches -> Destination -> Buyer
    Evidence / Compliance Assessment -> Rules -> Findings -> Severity -> Resolution

Warehouse/Movement and full Risk Assessment (satellite-derived) are
intentionally out of scope here — they depend on infrastructure (object
storage for movement events, satellite provider APIs) this pass doesn't
stand up. See README "what's not built" for the full list.
"""
import enum
import uuid
from datetime import date, datetime

from geoalchemy2 import Geometry
from sqlalchemy import (
    Numeric,
    JSON,
    Boolean,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class UserRole(str, enum.Enum):
    ADMIN = "admin"
    COMPLIANCE_REVIEWER = "compliance_reviewer"
    FIELD_AGENT = "field_agent"
    EXPORTER_STAFF = "exporter_staff"


class DocumentType(str, enum.Enum):
    FARMER_ID = "farmer_id"
    LAND_TITLE = "land_title"
    PURCHASE_RECEIPT = "purchase_receipt"
    EXPORT_CERTIFICATE = "export_certificate"
    PHYTOSANITARY_CERTIFICATE = "phytosanitary_certificate"
    OTHER = "other"


class LinkedEntityType(str, enum.Enum):
    FARMER = "farmer"
    BATCH = "batch"
    SHIPMENT = "shipment"


class FindingSeverity(str, enum.Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class FindingStatus(str, enum.Enum):
    OPEN = "open"
    RESOLVED = "resolved"
    WAIVED = "waived"  # explicit human override, requires reviewer + reason


# --- Organization / User -----------------------------------------------

class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(255))
    # exporter, cooperative, aggregator, processor, importer, trader, other
    organization_type: Mapped[str] = mapped_column(String(24), default="exporter", server_default="exporter")
    country_code: Mapped[str | None] = mapped_column(String(2), nullable=True)
    # Set by the platform team only. "verified" means the company was checked;
    # it never means anything is EUDR compliant.
    verification_status: Mapped[str] = mapped_column(String(16), default="unverified", server_default="unverified")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


ORGANIZATION_TYPES = {
    "exporter": "Exporter",
    "cooperative": "Cooperative",
    "aggregator": "Aggregator",
    "processor": "Processor",
    "importer": "EU importer",
    "trader": "Trader",
    "other": "Other",
}


class OrganizationRelationship(Base):
    """One organisation supplying another (migration 0010). Rows are never
    deleted; a relationship ends instead. It shares no records by itself."""
    __tablename__ = "organization_relationships"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    supplier_organization_id: Mapped[str | None] = mapped_column(ForeignKey("organizations.id"), nullable=True)
    buyer_organization_id: Mapped[str | None] = mapped_column(ForeignKey("organizations.id"), nullable=True)
    inviter_organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"))
    invitee_side: Mapped[str] = mapped_column(String(8))
    invite_email: Mapped[str] = mapped_column(String(255))
    invite_token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    invite_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    commodities: Mapped[list[str]] = mapped_column(ARRAY(String), default=list, server_default="{}")
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(12), default="invited", server_default="invited")
    invited_by_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    invited_by_name: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    responded_by_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_by_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    end_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class BatchTransformation(Base):
    """Split, merge, processing or transit loss (migration 0012). Inputs are
    fully consumed; inputs = outputs + loss, exactly."""
    __tablename__ = "batch_transformations"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"))
    kind: Mapped[str] = mapped_column(String(16))
    input_kg: Mapped[float] = mapped_column(Numeric(14, 3, asdecimal=False))
    output_kg: Mapped[float] = mapped_column(Numeric(14, 3, asdecimal=False))
    loss_kg: Mapped[float] = mapped_column(Numeric(14, 3, asdecimal=False), default=0)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_by_name: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class BatchLineage(Base):
    __tablename__ = "batch_lineage"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    transformation_id: Mapped[str] = mapped_column(ForeignKey("batch_transformations.id"))
    batch_id: Mapped[str] = mapped_column(ForeignKey("batches.id"))
    role: Mapped[str] = mapped_column(String(8))  # input | output
    quantity_kg: Mapped[float] = mapped_column(Numeric(14, 3, asdecimal=False))


class CustodyTransfer(Base):
    """A whole batch handed to a company the sender supplies (migration 0012)."""
    __tablename__ = "custody_transfers"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    batch_id: Mapped[str] = mapped_column(ForeignKey("batches.id"))
    from_organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"))
    to_organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"))
    relationship_id: Mapped[str] = mapped_column(ForeignKey("organization_relationships.id"))
    sent_kg: Mapped[float] = mapped_column(Numeric(14, 3, asdecimal=False))
    received_kg: Mapped[float | None] = mapped_column(Numeric(14, 3, asdecimal=False), nullable=True)
    status: Mapped[str] = mapped_column(String(12), default="proposed", server_default="proposed")
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    proposed_by_name: Mapped[str] = mapped_column(String(255))
    proposed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    responded_by_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    response_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    received_batch_id: Mapped[str | None] = mapped_column(ForeignKey("batches.id"), nullable=True)


class ShipmentGrant(Base):
    """One connected buyer may open one declared shipment (migration 0011).
    Revoked, never deleted."""
    __tablename__ = "shipment_grants"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    supplier_organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"))
    buyer_organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"))
    relationship_id: Mapped[str] = mapped_column(ForeignKey("organization_relationships.id"))
    shipment_id: Mapped[str] = mapped_column(ForeignKey("shipments.id"))
    include_documents: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    show_producer_names: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    source_share_id: Mapped[str | None] = mapped_column(ForeignKey("shipment_shares.id"), nullable=True)
    granted_by_name: Mapped[str] = mapped_column(String(255))
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_by_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    revoke_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    view_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    last_viewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    buyer_dds_reference: Mapped[str | None] = mapped_column(String(64), nullable=True)
    buyer_dds_verification_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    buyer_submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    buyer_submitted_by_name: Mapped[str | None] = mapped_column(String(255), nullable=True)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    name: Mapped[str] = mapped_column(String(255))
    email: Mapped[str] = mapped_column(String(255), unique=True)
    role: Mapped[UserRole] = mapped_column(Enum(UserRole, name="user_role", values_callable=lambda e: [m.value for m in e]))
    # Nullable so field agents can exist as records (for collection events)
    # without a dashboard login.
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(default=True)
    # Bumped on password change/reset or "sign out everywhere"; sessions
    # issued with an older number stop working immediately.
    session_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())



class OrganizationMembership(Base):
    """A user's role and access status within one organisation.

    users.organization_id remains the compatibility/default organisation
    until all application paths have moved to membership-aware resolution.
    """
    __tablename__ = "organization_memberships"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    # Stored as text with a CHECK constraint (migration 0008), not the
    # user_role enum type that users.role uses, so new roles can be added to
    # memberships without an ALTER TYPE. Values are UserRole values.
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active", server_default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


# --- Farmer / Farm -------------------------------------------------------

CONSENT_METHODS = {
    "signed_form": "Signed consent form",
    "thumbprint": "Thumbprint on consent form",
    "verbal_recorded": "Verbal consent, recorded",
    "digital": "Agreed on a phone or tablet",
}


class Farmer(Base):
    __tablename__ = "farmers"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    full_name: Mapped[str] = mapped_column(String(255))
    phone_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    national_id_number: Mapped[str | None] = mapped_column(String(128), nullable=True)
    community: Mapped[str | None] = mapped_column(String(255), nullable=True)
    state: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # Consent to collect and share this farmer's data (NDPA). method is one
    # of CONSENT_METHODS; withdrawal is recorded, never deleted.
    consent_given_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    consent_method: Mapped[str | None] = mapped_column(String(32), nullable=True)
    consent_recorded_by_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    consent_withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Set once the farmer's name, phone and ID have been removed on request.
    anonymised_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    client_ref: Mapped[str | None] = mapped_column(String(64), nullable=True)  # id from an offline phone
    external_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)  # customer's own code

    farms: Mapped[list["Farm"]] = relationship(back_populates="farmer")


class Farm(Base):
    __tablename__ = "farms"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    farmer_id: Mapped[str | None] = mapped_column(ForeignKey("farmers.id"), nullable=True, index=True)
    name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Nullable deliberately — "missing geolocation" is itself a compliance
    # finding (see services/rules/farm_rules.py), not something we should
    # force at the DB layer and lose visibility into.
    polygon: Mapped[str | None] = mapped_column(Geometry("POLYGON", srid=4326), nullable=True)
    area_hectares: Mapped[float | None] = mapped_column(Float, nullable=True)
    client_ref: Mapped[str | None] = mapped_column(String(64), nullable=True)
    external_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    farmer: Mapped["Farmer | None"] = relationship(back_populates="farms")
    harvests: Mapped[list["Harvest"]] = relationship(back_populates="farm")
    collection_events: Mapped[list["CollectionEvent"]] = relationship(back_populates="farm")


# --- Harvest / Collection -------------------------------------------------

class Harvest(Base):
    """A farmer's self-reported harvest — the doc's Harvest -> Quantity ->
    Date -> Farm. Distinct from CollectionEvent: a harvest is what the
    farmer says they picked, a collection event is what an agent actually
    weighed and took away. Comparing the two is rule
    collection_weight_exceeds_harvest in services/rules/collection_rules.py."""

    __tablename__ = "harvests"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    farm_id: Mapped[str] = mapped_column(ForeignKey("farms.id"), index=True)
    harvest_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    quantity_kg: Mapped[float] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    farm: Mapped["Farm"] = relationship(back_populates="harvests")


class CollectionEvent(Base):
    __tablename__ = "collection_events"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    farm_id: Mapped[str] = mapped_column(ForeignKey("farms.id"), index=True)
    agent_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    weight_kg: Mapped[float] = mapped_column(Float)
    quality_grade: Mapped[str | None] = mapped_column(String(64), nullable=True)
    location_recorded: Mapped[bool] = mapped_column(default=False)
    collected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    farm: Mapped["Farm"] = relationship(back_populates="collection_events")
    batch_inputs: Mapped[list["BatchInput"]] = relationship(back_populates="collection_event")


# --- Batch / Shipment ------------------------------------------------------

class Batch(Base):
    """Batch/Lot -> Inputs -> Transformations -> Outputs. `output_kg` is
    what left the batching process; the sum of linked BatchInput.quantity_kg
    is what went in. Rule batch_quantity_mismatch in
    services/rules/batch_rules.py checks the two agree within tolerance —
    the core anti-fraud check against phantom volume entering the chain."""

    __tablename__ = "batches"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    output_kg: Mapped[float] = mapped_column(Float)
    # open: can ship, transform or transfer. consumed: used up by a
    # transformation. in_transfer: offered to another company (migration 0012).
    status: Mapped[str] = mapped_column(String(16), default="open", server_default="open")
    label: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # collections | transformation | transfer
    origin: Mapped[str] = mapped_column(String(16), default="collections", server_default="collections")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    inputs: Mapped[list["BatchInput"]] = relationship(back_populates="batch", foreign_keys="BatchInput.batch_id")
    shipment_links: Mapped[list["ShipmentBatch"]] = relationship(back_populates="batch")


class BatchInput(Base):
    """Link table: which collection events (and therefore which farms)
    fed into a batch, and how much of each. This is the edge the
    traceability graph (strategy doc section 2) walks backward from
    shipment to farm."""

    __tablename__ = "batch_inputs"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    batch_id: Mapped[str] = mapped_column(ForeignKey("batches.id"), index=True)
    collection_event_id: Mapped[str] = mapped_column(ForeignKey("collection_events.id"), index=True)
    quantity_kg: Mapped[float] = mapped_column(Float)
    # Set on rows created by a transformation: the kilos attributed to this
    # collection through a parent batch. They never count against the
    # collection's unbatched weight (the original allocation already did).
    derived_from_batch_id: Mapped[str | None] = mapped_column(ForeignKey("batches.id"), nullable=True)

    batch: Mapped["Batch"] = relationship(back_populates="inputs", foreign_keys=[batch_id])
    collection_event: Mapped["CollectionEvent"] = relationship(back_populates="batch_inputs")


class Shipment(Base):
    __tablename__ = "shipments"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    destination_country: Mapped[str | None] = mapped_column(String(128), nullable=True)
    buyer_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    reference: Mapped[str | None] = mapped_column(String(64), nullable=True)
    commodity: Mapped[str] = mapped_column(String(64), default="cocoa")
    hs_code: Mapped[str] = mapped_column(String(16), default="1801")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    batch_links: Mapped[list["ShipmentBatch"]] = relationship(back_populates="shipment")
    assessments: Mapped[list["ComplianceAssessment"]] = relationship(back_populates="shipment")


class ShipmentBatch(Base):
    __tablename__ = "shipment_batches"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    shipment_id: Mapped[str] = mapped_column(ForeignKey("shipments.id"), index=True)
    batch_id: Mapped[str] = mapped_column(ForeignKey("batches.id"), index=True)

    shipment: Mapped["Shipment"] = relationship(back_populates="batch_links")
    batch: Mapped["Batch"] = relationship(back_populates="shipment_links")


# --- Document / Evidence ----------------------------------------------------

class Document(Base):
    """Evidence -> Source -> Entity -> Timestamp. `linked_to_type` +
    `linked_to_id` is a lightweight polymorphic FK (farmer/batch/shipment)
    rather than three nullable FK columns — deliberate simplicity for a
    first pass; revisit if document volume or query patterns justify a
    proper join table per entity type."""

    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    document_type: Mapped[DocumentType] = mapped_column(Enum(DocumentType, name="document_type", values_callable=lambda e: [m.value for m in e]))
    linked_to_type: Mapped[LinkedEntityType] = mapped_column(
        Enum(LinkedEntityType, name="linked_entity_type", values_callable=lambda e: [m.value for m in e])
    )
    linked_to_id: Mapped[str] = mapped_column(String(64), index=True)

    object_key: Mapped[str] = mapped_column(String(512))
    original_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    content_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    # Structured fields pulled by OCR — see services/ocr.py. Nullable
    # because extraction is async and can fail; a document with no
    # extraction yet is not itself a compliance failure.
    extracted_fields: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    extraction_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# --- Compliance ---------------------------------------------------------

class ComplianceAssessment(Base):
    __tablename__ = "compliance_assessments"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    shipment_id: Mapped[str] = mapped_column(ForeignKey("shipments.id"), index=True)
    readiness_score: Mapped[int] = mapped_column(Integer)
    is_blocked: Mapped[bool] = mapped_column(default=False)  # True if any CRITICAL finding is open
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    shipment: Mapped["Shipment"] = relationship(back_populates="assessments")
    findings: Mapped[list["ComplianceFinding"]] = relationship(back_populates="assessment")


class ComplianceFinding(Base):
    __tablename__ = "compliance_findings"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    assessment_id: Mapped[str] = mapped_column(ForeignKey("compliance_assessments.id"), index=True)

    rule_id: Mapped[str] = mapped_column(String(128), index=True)
    severity: Mapped[FindingSeverity] = mapped_column(Enum(FindingSeverity, name="finding_severity", values_callable=lambda e: [m.value for m in e]))
    title: Mapped[str] = mapped_column(String(255))
    message: Mapped[str] = mapped_column(Text)
    remediation: Mapped[str] = mapped_column(Text)

    entity_type: Mapped[str] = mapped_column(String(64))  # "farm" | "harvest" | "batch" | ...
    entity_id: Mapped[str] = mapped_column(String(64))

    status: Mapped[FindingStatus] = mapped_column(
        Enum(FindingStatus, name="finding_status", values_callable=lambda e: [m.value for m in e]), default=FindingStatus.OPEN
    )
    reviewer_user_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    assessment: Mapped["ComplianceAssessment"] = relationship(back_populates="findings")


# --- Deforestation screening ---------------------------------------------


class FarmScreening(Base):
    """One deforestation-risk result for one farm boundary. Immutable: a
    re-screen adds a new row. `polygon_hash` records which boundary was
    screened, so a result goes stale the moment the boundary is redrawn."""

    __tablename__ = "farm_screenings"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    farm_id: Mapped[str] = mapped_column(ForeignKey("farms.id"), index=True)
    job_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    provider: Mapped[str] = mapped_column(String(32))  # "whisp" | "demo"
    commodity: Mapped[str] = mapped_column(String(64), default="cocoa")
    risk: Mapped[str] = mapped_column(String(32))  # "low" | "high" | "more_info_needed"
    indicators: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    polygon_hash: Mapped[str] = mapped_column(String(64))
    screened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ScreeningJob(Base):
    __tablename__ = "screening_jobs"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    requested_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    provider: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(32), default="queued")  # queued|running|done|failed
    farm_ids: Mapped[list | None] = mapped_column(JSON, nullable=True)
    farm_count: Mapped[int] = mapped_column(Integer, default=0)
    done_count: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# --- Accounts & security (Phase 1) ----------------------------------------


class AuthToken(Base):
    """One-time tokens for password resets and invitations. Only a SHA-256
    hash of the token is stored, so a database leak can't be replayed."""

    __tablename__ = "auth_tokens"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    purpose: Mapped[str] = mapped_column(String(16))  # "reset" | "invite"
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LoginAttempt(Base):
    """Every sign-in / reset attempt. Kept in the database (not memory) so
    rate limits hold across serverless instances."""

    __tablename__ = "login_attempts"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), index=True)
    ip: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    kind: Mapped[str] = mapped_column(String(16), default="login")  # "login" | "reset"
    success: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class AuditEvent(Base):
    """Append-only history of who did what. The database refuses UPDATE and
    DELETE on this table (trigger in schema.sql / migration 0002)."""

    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    organization_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    user_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    action: Mapped[str] = mapped_column(String(64), index=True)
    entity_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    entity_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    summary: Mapped[str] = mapped_column(Text)
    changes: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


# --- Declarations and waivers ---------------------------------------------


class ShipmentDeclaration(Base):
    """A shipment declared for its EU due diligence statement (DDS).

    Declaring freezes a copy of the evidence pack and the plot GeoJSON exactly
    as they stood, and locks the shipment against edits, so what was declared
    can always be shown later (EUDR requires keeping it for 5 years). Only the
    TRACES reference numbers can be added afterwards. Withdrawing (to amend)
    unlocks the shipment but keeps this row; the next declaration is a new
    version. The database refuses to delete rows or change the frozen copy
    (trigger in migration 0004)."""

    __tablename__ = "shipment_declarations"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    shipment_id: Mapped[str] = mapped_column(ForeignKey("shipments.id"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    declared_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    declared_by_user_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    declared_by_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    assessment_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    readiness_score: Mapped[int] = mapped_column(Integer)
    evidence_pack: Mapped[dict] = mapped_column(JSON)
    geojson: Mapped[dict] = mapped_column(JSON)
    # From the EU Information System (TRACES) once the DDS is filed
    dds_reference: Mapped[str | None] = mapped_column(String(64), nullable=True)
    dds_verification_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    withdrawn_by_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    withdrawn_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class FindingWaiver(Base):
    """A reviewer's decision that one finding (rule + record) on one shipment
    does not apply, with the reason. Waived findings stay visible but don't
    lower the score or block the shipment. Revoking keeps the row."""

    __tablename__ = "finding_waivers"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    shipment_id: Mapped[str] = mapped_column(ForeignKey("shipments.id"), index=True)
    rule_id: Mapped[str] = mapped_column(String(128))
    entity_id: Mapped[str] = mapped_column(String(64))
    reason: Mapped[str] = mapped_column(Text)
    waived_by_user_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    waived_by_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_by_name: Mapped[str | None] = mapped_column(String(255), nullable=True)


# --- WalkProof: boundary walks ---------------------------------------------


class BoundaryWalk(Base):
    """A field agent's GPS walk of a farm's boundary, checked against the
    boundary drawn in Ala Trace (services/walkproof.py). A walk is evidence,
    so it is never edited or deleted (trigger in migration 0005); walking
    again adds a new one. polygon_hash records which version of the
    boundary it was checked against, so a later redraw shows the walk as
    belonging to the old boundary. Shown on the farm and in the evidence
    pack only: it never changes the readiness score."""

    __tablename__ = "boundary_walks"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    farm_id: Mapped[str] = mapped_column(ForeignKey("farms.id"), index=True)
    agent_user_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    recorded_by_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source: Mapped[str] = mapped_column(String(32))  # gpx | geojson | app
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    point_count: Mapped[int] = mapped_column(Integer)
    track: Mapped[list] = mapped_column(JSON)  # [[lon, lat, iso_time|null, accuracy_m|null], ...]
    polygon_hash: Mapped[str] = mapped_column(String(64))
    verdict: Mapped[str] = mapped_column(String(32), index=True)
    summary: Mapped[str] = mapped_column(Text)
    overlap_ratio: Mapped[float] = mapped_column(Float)
    closure_gap_m: Mapped[float] = mapped_column(Float)
    mean_deviation_m: Mapped[float] = mapped_column(Float)
    perimeter_coverage: Mapped[float] = mapped_column(Float)
    walked_distance_m: Mapped[float] = mapped_column(Float)
    duration_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    median_accuracy_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    mock_location: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    step_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    checks: Mapped[list] = mapped_column(JSON)
    client_ref: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ShipmentRiskAssessment(Base):
    """The written risk assessment and mitigation record for one shipment
    (EUDR Articles 10 and 11): which risks were looked at, what was done
    about them, and the conclusion that the remaining risk is negligible,
    signed by a reviewer. Saving again adds a new version; the latest one
    counts. A shipment can only be declared once the latest concludes
    "negligible". Never edited or deleted (trigger in migration 0006)."""

    __tablename__ = "shipment_risk_assessments"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    shipment_id: Mapped[str] = mapped_column(ForeignKey("shipments.id"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    country_risk: Mapped[str] = mapped_column(String(16))  # low | standard | high
    risks: Mapped[list] = mapped_column(JSON)  # [{criterion, level, note}]
    mitigation: Mapped[list] = mapped_column(JSON)  # [{action, done}]
    conclusion: Mapped[str] = mapped_column(String(32))  # negligible | not_negligible
    summary: Mapped[str] = mapped_column(Text)
    assessed_by_user_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    assessed_by_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ShipmentShare(Base):
    """A private link that lets a buyer (usually the EU importer who files
    the DDS) open a declared shipment's frozen evidence without an account,
    and send back the DDS reference number they got from the EU system.
    Only a hash of the link's token is stored. Links expire and can be
    revoked; the row is kept either way."""

    __tablename__ = "shipment_shares"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    shipment_id: Mapped[str] = mapped_column(ForeignKey("shipments.id"), index=True)
    declaration_id: Mapped[str] = mapped_column(ForeignKey("shipment_declarations.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    recipient_name: Mapped[str] = mapped_column(String(255))
    recipient_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_by_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    view_count: Mapped[int] = mapped_column(Integer, default=0)
    last_viewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Sent back by the buyer
    buyer_company: Mapped[str | None] = mapped_column(String(255), nullable=True)
    buyer_dds_reference: Mapped[str | None] = mapped_column(String(64), nullable=True)
    buyer_dds_verification_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    buyer_submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# --- Due diligence statements ------------------------------------------------


class DdsStatement(Base):
    """A due diligence statement filed in the EU Information System, usually by
    the EU importer. One statement can cover several declared shipments, up to
    its declared quantity (net mass, kg) and for at most 12 months after it was
    submitted (Commission EUDR FAQ 5.19). Recording it here does not file it:
    Ala Trace keeps the reference and counts declared shipments against it.
    Withdrawing keeps the row; the database refuses deletes (migration 0009)."""

    __tablename__ = "dds_statements"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    reference_number: Mapped[str] = mapped_column(String(64))
    verification_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    operator_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    operator_role: Mapped[str] = mapped_column(String(24), default="importer")
    commodity: Mapped[str] = mapped_column(String(64), default="cocoa")
    declared_quantity_kg: Mapped[float] = mapped_column(Numeric(14, 3, asdecimal=False))
    submitted_on: Mapped[date] = mapped_column(Date)
    covers_until: Mapped[date] = mapped_column(Date)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_by_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    withdrawn_by_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    withdrawn_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    allocations: Mapped[list["DdsAllocation"]] = relationship(back_populates="statement", order_by="DdsAllocation.created_at")


class DdsAllocation(Base):
    """One shipment declaration counted against a statement, and how many kg
    of the statement's quantity it uses. Releasing keeps the row."""

    __tablename__ = "dds_allocations"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    dds_statement_id: Mapped[str] = mapped_column(ForeignKey("dds_statements.id"), index=True)
    shipment_declaration_id: Mapped[str] = mapped_column(ForeignKey("shipment_declarations.id"), index=True)
    shipment_id: Mapped[str] = mapped_column(ForeignKey("shipments.id"), index=True)
    quantity_kg: Mapped[float] = mapped_column(Numeric(14, 3, asdecimal=False))
    created_by_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    released_by_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    released_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    statement: Mapped[DdsStatement] = relationship(back_populates="allocations")

