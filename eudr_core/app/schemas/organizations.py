from datetime import datetime
import re

from pydantic import BaseModel, Field, field_validator

from app.models.core import ORGANIZATION_TYPES

COMMODITIES = {"cocoa", "coffee", "palm_oil", "rubber", "soya", "cattle", "wood"}
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class OrganizationProfileOut(BaseModel):
    id: str
    name: str
    organization_type: str
    organization_type_label: str = ""
    country_code: str | None = None
    verification_status: str
    model_config = {"from_attributes": True}


class OrganizationProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=255)
    organization_type: str | None = None
    country_code: str | None = None

    @field_validator("name")
    @classmethod
    def _name(cls, v):
        return v.strip() if v else v

    @field_validator("organization_type")
    @classmethod
    def _type(cls, v):
        if v is not None and v not in ORGANIZATION_TYPES:
            raise ValueError(f"Choose one of: {', '.join(ORGANIZATION_TYPES)}")
        return v

    @field_validator("country_code")
    @classmethod
    def _country(cls, v):
        if v is None or v == "":
            return None
        v = v.strip().upper()
        if not re.fullmatch(r"[A-Z]{2}", v):
            raise ValueError("Use the two-letter country code, e.g. NG or NL")
        return v


class PartnerOut(BaseModel):
    """What one side of a relationship sees of the other: name, type and
    country. Nothing else about the other organisation."""
    id: str
    name: str
    organization_type: str
    organization_type_label: str
    country_code: str | None = None
    verification_status: str


class RelationshipInvite(BaseModel):
    email: str = Field(max_length=255)
    # The side the invited organisation will be on.
    their_side: str
    commodities: list[str] = Field(default_factory=lambda: ["cocoa"], max_length=7)
    message: str | None = Field(default=None, max_length=1000)

    @field_validator("email")
    @classmethod
    def _email(cls, v):
        v = v.strip().lower()
        if not _EMAIL.match(v):
            raise ValueError("Enter a valid email address")
        return v

    @field_validator("their_side")
    @classmethod
    def _side(cls, v):
        if v not in ("buyer", "supplier"):
            raise ValueError("their_side is 'buyer' or 'supplier'")
        return v

    @field_validator("commodities")
    @classmethod
    def _commodities(cls, v):
        v = sorted({c.strip().lower() for c in v if c and c.strip()})
        if not v:
            raise ValueError("Name at least one commodity")
        bad = [c for c in v if c not in COMMODITIES]
        if bad:
            raise ValueError(f"Unknown commodity: {', '.join(bad)}")
        return v

    @field_validator("message")
    @classmethod
    def _message(cls, v):
        return v.strip() or None if v else None


class RelationshipAccept(BaseModel):
    token: str = Field(min_length=10, max_length=100)


class RelationshipEnd(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)


class RelationshipOut(BaseModel):
    id: str
    status: str
    # Which side the signed-in organisation is on, and the other party.
    my_side: str
    partner: PartnerOut | None = None
    commodities: list[str]
    message: str | None = None
    # Only shown to the organisation that sent the invitation.
    invite_email: str | None = None
    invited_by_name: str
    invited_by_my_organization: bool
    created_at: datetime | None = None
    responded_at: datetime | None = None
    responded_by_name: str | None = None
    ended_at: datetime | None = None
    ended_by_name: str | None = None
    end_reason: str | None = None


class IncomingInvitationOut(BaseModel):
    """An invitation addressed to the signed-in person's email."""
    id: str
    from_organization: PartnerOut
    my_side: str
    commodities: list[str]
    message: str | None = None
    invited_by_name: str
    created_at: datetime | None = None
    expires_at: datetime | None = None


class RelationshipInviteResult(BaseModel):
    relationship: RelationshipOut
    email_sent: bool
    # Shown only when the email couldn't be sent, so the admin can pass it on.
    invite_url: str | None = None
