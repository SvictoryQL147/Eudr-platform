from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

# --- Auth / Users ---------------------------------------------------------


class GoogleSignInIn(BaseModel):
    # The ID token Google's sign-in button hands the browser.
    credential: str = Field(min_length=20, max_length=4096)
    # Only when creating a new company account with Google.
    organization_name: str | None = Field(default=None, min_length=2, max_length=255)


class RegisterIn(BaseModel):
    organization_name: str = Field(min_length=2, max_length=255)
    name: str = Field(min_length=2, max_length=255)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def _lower(cls, v: str) -> str:
        v = v.strip().lower()
        if "@" not in v or "." not in v.split("@")[-1]:
            raise ValueError("Enter a valid email address")
        return v


class LoginIn(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: str
    organization_id: str
    name: str
    email: str
    role: str
    is_active: bool
    created_at: datetime | None = None
    last_login_at: datetime | None = None
    # Can sign in (has set a password). False for record-only field agents
    # and for people who haven't accepted their invitation yet.
    has_login: bool = True
    # An unused, unexpired invitation is waiting for this person.
    invite_pending: bool = False
    # Belongs to this team through a membership; their account was created
    # in another organisation.
    member_elsewhere: bool = False

    @field_validator("role", mode="before")
    @classmethod
    def _role(cls, v: Any) -> str:
        return v.value if hasattr(v, "value") else v

    model_config = {"from_attributes": True}


class OrganizationOut(BaseModel):
    id: str
    name: str
    model_config = {"from_attributes": True}


class TokenOut(BaseModel):
    # The dashboard ignores this and uses the httpOnly cookie; it's here
    # for API clients and scripts that prefer a Bearer header.
    access_token: str
    token_type: str = "bearer"
    user: UserOut
    organization: OrganizationOut
    permissions: list[str] = []


class MeOut(BaseModel):
    user: UserOut
    organization: OrganizationOut
    permissions: list[str] = []


class OrganizationChoiceOut(BaseModel):
    """One organisation the signed-in person can act for."""
    id: str
    name: str
    role: str
    role_label: str
    is_current: bool = False
    # users.organization_id: where the account was created.
    is_home: bool = False


class MembershipInvitationOut(BaseModel):
    """An invitation to join another organisation's team."""
    id: str
    organization_id: str
    organization_name: str
    role: str
    role_label: str
    created_at: datetime | None = None


class SwitchOrganizationIn(BaseModel):
    organization_id: str = Field(min_length=1, max_length=64)


class ForgotPasswordIn(BaseModel):
    email: str


class ResetPasswordIn(BaseModel):
    token: str
    password: str = Field(max_length=128)


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(max_length=128)


class AcceptInviteIn(BaseModel):
    token: str
    password: str = Field(max_length=128)


class InviteInfoOut(BaseModel):
    email: str
    name: str
    organization_name: str
    role: str


class InviteIn(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    email: str
    role: str = "exporter_staff"

    @field_validator("email")
    @classmethod
    def _lower(cls, v: str) -> str:
        v = v.strip().lower()
        if "@" not in v or "." not in v.split("@")[-1]:
            raise ValueError("Enter a valid email address")
        return v


class InviteOut(BaseModel):
    user: UserOut
    email_sent: bool
    # Only filled when the email couldn't be sent (e.g. email not set up
    # yet), so the admin can pass the link on themselves.
    invite_url: str | None = None


class UserUpdate(BaseModel):
    role: str | None = None
    is_active: bool | None = None


class AuditEventOut(BaseModel):
    id: str
    user_name: str | None
    action: str
    entity_type: str | None
    entity_id: str | None
    summary: str
    changes: dict | None = None
    created_at: datetime
    model_config = {"from_attributes": True}


class UserCreate(BaseModel):
    name: str = Field(min_length=2)
    email: str
    role: str = "exporter_staff"
    # Optional: field agents can be created without a dashboard login.
    password: str | None = Field(default=None, min_length=8)

    @field_validator("email")
    @classmethod
    def _lower(cls, v: str) -> str:
        return v.strip().lower()


# --- Farmer / Farm ----------------------------------------------------


class FarmerCreate(BaseModel):
    # Ignored if sent: the organization always comes from the signed-in user.
    organization_id: str | None = None
    full_name: str = Field(min_length=2, max_length=255)
    phone_number: str | None = Field(default=None, max_length=64)
    national_id_number: str | None = Field(default=None, max_length=128)
    community: str | None = Field(default=None, max_length=255)
    state: str | None = Field(default=None, max_length=128)
    # How the farmer agreed to their data being collected and shared.
    consent_method: str | None = None
    consent_given_at: datetime | None = None
    external_ref: str | None = Field(default=None, max_length=128)


class ConsentIn(BaseModel):
    method: str
    given_at: datetime | None = None


class FarmerUpdate(BaseModel):
    full_name: str | None = None
    phone_number: str | None = None
    national_id_number: str | None = None
    community: str | None = None
    state: str | None = None


class FarmerOut(BaseModel):
    id: str
    full_name: str
    phone_number: str | None
    national_id_number: str | None
    community: str | None = None
    state: str | None = None
    created_at: datetime | None = None
    consent_given_at: datetime | None = None
    consent_method: str | None = None
    consent_recorded_by_name: str | None = None
    consent_withdrawn_at: datetime | None = None
    anonymised_at: datetime | None = None
    external_ref: str | None = None
    model_config = {"from_attributes": True}


class FarmerListItem(FarmerOut):
    farm_count: int = 0
    mapped_farm_count: int = 0
    total_hectares: float = 0.0


class FarmCreate(BaseModel):
    organization_id: str | None = None
    farmer_id: str | None = None
    name: str | None = None
    # GeoJSON-style ring: [[lon, lat], [lon, lat], ...]. Optional — a farm
    # can be registered before it's mapped; missing_geolocation will flag it.
    polygon_ring: list[tuple[float, float]] | None = Field(default=None, max_length=5000)
    area_hectares: float | None = None


class FarmUpdate(BaseModel):
    farmer_id: str | None = None
    name: str | None = None
    polygon_ring: list[tuple[float, float]] | None = Field(default=None, max_length=5000)
    clear_polygon: bool = False


class FarmOut(BaseModel):
    id: str
    farmer_id: str | None
    name: str | None
    area_hectares: float | None
    model_config = {"from_attributes": True}


class FarmDetail(FarmOut):
    farmer_name: str | None = None
    has_geolocation: bool = False
    polygon_ring: list[list[float]] | None = Field(default=None, max_length=5000)  # [[lon, lat], ...]
    centroid: list[float] | None = None  # [lon, lat]
    polygon_is_valid: bool | None = None
    harvested_kg: float = 0.0
    collected_kg: float = 0.0
    created_at: datetime | None = None
    # Latest deforestation screening of the CURRENT boundary (None = not screened)
    deforestation_risk: str | None = None
    screening_provider: str | None = None
    screened_at: datetime | None = None
    screening_indicators: dict | None = None
    screening_outdated: bool = False  # screened, but boundary changed since


# --- Harvest / Collection ------------------------------------------------


class HarvestCreate(BaseModel):
    farm_id: str
    harvest_date: date | None = None
    quantity_kg: float = Field(gt=0)


class HarvestOut(BaseModel):
    id: str
    farm_id: str
    harvest_date: date | None
    quantity_kg: float
    model_config = {"from_attributes": True}


class HarvestListItem(HarvestOut):
    farm_name: str | None = None
    farmer_name: str | None = None
    created_at: datetime | None = None


class CollectionEventCreate(BaseModel):
    farm_id: str
    agent_user_id: str | None = None
    weight_kg: float = Field(gt=0)
    quality_grade: str | None = None
    location_recorded: bool = False
    collected_at: datetime | None = None


class CollectionEventOut(BaseModel):
    id: str
    farm_id: str
    weight_kg: float
    model_config = {"from_attributes": True}


class CollectionListItem(CollectionEventOut):
    farm_name: str | None = None
    farmer_name: str | None = None
    agent_name: str | None = None
    agent_user_id: str | None = None
    quality_grade: str | None = None
    location_recorded: bool = False
    collected_at: datetime | None = None
    created_at: datetime | None = None
    batched_kg: float = 0.0
    available_kg: float = 0.0


# --- Batch / Shipment ------------------------------------------------------


class BatchInputCreate(BaseModel):
    collection_event_id: str
    quantity_kg: float = Field(gt=0)


class BatchCreate(BaseModel):
    organization_id: str | None = None
    output_kg: float = Field(gt=0)
    label: str | None = Field(default=None, max_length=64)
    inputs: list[BatchInputCreate] = Field(default_factory=list)


class BatchOut(BaseModel):
    id: str
    output_kg: float
    status: str = "open"
    label: str | None = None
    origin: str = "collections"
    model_config = {"from_attributes": True}


class BatchInputDetail(BaseModel):
    collection_event_id: str
    quantity_kg: float
    farm_id: str | None = None
    farm_name: str | None = None
    farmer_name: str | None = None


class BatchListItem(BatchOut):
    created_at: datetime | None = None
    input_total_kg: float = 0.0
    input_count: int = 0
    farm_count: int = 0
    shipment_ids: list[str] = Field(default_factory=list)
    inputs: list[BatchInputDetail] = Field(default_factory=list)


class ShipmentCreate(BaseModel):
    organization_id: str | None = None
    destination_country: str | None = None
    buyer_name: str | None = None
    reference: str | None = None
    commodity: str = "cocoa"
    hs_code: str = "1801"
    batch_ids: list[str] = Field(default_factory=list)


class ShipmentUpdate(BaseModel):
    destination_country: str | None = None
    buyer_name: str | None = None
    reference: str | None = None
    commodity: str | None = None
    hs_code: str | None = None
    add_batch_ids: list[str] = Field(default_factory=list)
    remove_batch_ids: list[str] = Field(default_factory=list)


class ShipmentOut(BaseModel):
    id: str
    destination_country: str | None
    buyer_name: str | None
    reference: str | None = None
    commodity: str | None = None
    hs_code: str | None = None
    model_config = {"from_attributes": True}


class ShipmentListItem(ShipmentOut):
    status: str = "draft"  # "draft" | "declared"
    declared_at: datetime | None = None
    dds_reference: str | None = None
    created_at: datetime | None = None
    batch_count: int = 0
    net_mass_kg: float = 0.0
    latest_score: int | None = None
    is_blocked: bool | None = None
    last_assessed_at: datetime | None = None
    open_findings: int = 0


# --- Document -----------------------------------------------------------


class DocumentCreate(BaseModel):
    organization_id: str | None = None
    document_type: str
    linked_to_type: str
    linked_to_id: str
    object_key: str
    expiry_date: date | None = None


class DocumentOut(BaseModel):
    id: str
    document_type: str
    linked_to_type: str
    linked_to_id: str
    expiry_date: date | None
    original_filename: str | None = None
    content_type: str | None = None
    size_bytes: int | None = None
    uploaded_at: datetime | None = None
    has_file: bool = False

    @field_validator("document_type", "linked_to_type", mode="before")
    @classmethod
    def _enum(cls, v: Any) -> str:
        return v.value if hasattr(v, "value") else v

    model_config = {"from_attributes": True}


# --- Compliance -----------------------------------------------------------


class FindingOut(BaseModel):
    rule_id: str
    severity: str
    title: str
    message: str
    remediation: str
    entity_type: str
    entity_id: str
    status: str = "open"  # "open" | "waived"
    waivable: bool = True
    waiver_id: str | None = None
    waiver_reason: str | None = None
    waived_by: str | None = None


class ReadinessOut(BaseModel):
    shipment_id: str
    score: int
    is_blocked: bool
    computed_at: datetime
    findings: list[FindingOut]


class AssessmentSummary(BaseModel):
    id: str
    score: int
    is_blocked: bool
    computed_at: datetime
    finding_count: int


# --- Waivers and declarations ---------------------------------------------


class WaiverCreate(BaseModel):
    rule_id: str = Field(min_length=1, max_length=128)
    entity_id: str = Field(min_length=1, max_length=64)
    reason: str = Field(min_length=20, max_length=2000)


class WaiverOut(BaseModel):
    id: str
    rule_id: str
    entity_id: str
    reason: str
    waived_by_name: str | None
    created_at: datetime
    revoked_at: datetime | None = None
    revoked_by_name: str | None = None
    model_config = {"from_attributes": True}


class DeclarationUpdate(BaseModel):
    dds_reference: str | None = Field(default=None, max_length=64)
    dds_verification_number: str | None = Field(default=None, max_length=64)


class DeclarationWithdraw(BaseModel):
    reason: str = Field(min_length=10, max_length=2000)


class DeclarationOut(BaseModel):
    id: str
    version: int
    declared_at: datetime
    declared_by_name: str | None
    readiness_score: int
    dds_reference: str | None = None
    dds_verification_number: str | None = None
    withdrawn_at: datetime | None = None
    withdrawn_by_name: str | None = None
    withdrawn_reason: str | None = None
    model_config = {"from_attributes": True}


# --- Risk assessment (EUDR Art. 10/11) and buyer share links --------------


class RiskItem(BaseModel):
    criterion: str = Field(min_length=1, max_length=64)
    level: Literal["low", "medium", "high"]
    note: str = Field(default="", max_length=2000)


class MitigationItem(BaseModel):
    action: str = Field(min_length=3, max_length=1000)
    done: bool = False


class RiskAssessmentCreate(BaseModel):
    country_risk: Literal["low", "standard", "high"]
    risks: list[RiskItem] = Field(min_length=1, max_length=40)
    mitigation: list[MitigationItem] = Field(default_factory=list, max_length=40)
    conclusion: Literal["negligible", "not_negligible"]
    summary: str = Field(min_length=20, max_length=4000)


class RiskAssessmentOut(BaseModel):
    id: str
    version: int
    country_risk: str
    risks: list[dict]
    mitigation: list[dict]
    conclusion: str
    summary: str
    assessed_by_name: str | None
    created_at: datetime
    model_config = {"from_attributes": True}


class ShareCreate(BaseModel):
    recipient_name: str = Field(min_length=2, max_length=255)
    recipient_email: str | None = Field(default=None, max_length=255)
    expires_in_days: int = Field(default=90, ge=1, le=365)


class ShareOut(BaseModel):
    id: str
    declaration_id: str
    recipient_name: str
    recipient_email: str | None = None
    created_by_name: str | None = None
    created_at: datetime
    expires_at: datetime
    revoked_at: datetime | None = None
    view_count: int = 0
    last_viewed_at: datetime | None = None
    buyer_company: str | None = None
    buyer_dds_reference: str | None = None
    buyer_dds_verification_number: str | None = None
    buyer_submitted_at: datetime | None = None
    url: str | None = None  # only when the link is created; never stored
    model_config = {"from_attributes": True}


class BuyerReferenceIn(BaseModel):
    company: str = Field(min_length=2, max_length=255)
    dds_reference: str = Field(min_length=4, max_length=64)
    dds_verification_number: str | None = Field(default=None, max_length=64)
