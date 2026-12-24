"""Request and response shapes for due diligence statements."""
from datetime import date, datetime, timedelta
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

OperatorRole = Literal["importer", "exporter", "trader", "other"]
# Computed, never stored: what a statement can be used for today.
StatementState = Literal["active", "expiring", "exhausted", "expired", "withdrawn"]

MAX_COVER_DAYS = 365


class DdsStatementCreate(BaseModel):
    reference_number: str = Field(min_length=1, max_length=64)
    verification_number: str | None = Field(default=None, max_length=64)
    operator_name: str | None = Field(default=None, max_length=255)
    operator_role: OperatorRole = "importer"
    commodity: str = Field(default="cocoa", min_length=2, max_length=64)
    declared_quantity_kg: float = Field(gt=0, le=1_000_000_000)
    submitted_on: date
    # Defaults to the longest period a statement may cover: 12 months.
    covers_until: date | None = None
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("reference_number", "verification_number", "operator_name", "notes")
    @classmethod
    def _strip(cls, v):
        if v is None:
            return v
        v = v.strip()
        return v or None

    @field_validator("commodity")
    @classmethod
    def _commodity(cls, v: str) -> str:
        return v.strip().lower()

    @model_validator(mode="after")
    def _period(self):
        if not self.reference_number:
            raise ValueError("Enter the statement's reference number")
        if self.submitted_on > date.today():
            raise ValueError("The submission date can't be in the future")
        if self.covers_until is None:
            self.covers_until = self.submitted_on + timedelta(days=MAX_COVER_DAYS)
        if self.covers_until < self.submitted_on:
            raise ValueError("The end of the period can't be before the submission date")
        if self.covers_until > self.submitted_on + timedelta(days=MAX_COVER_DAYS):
            raise ValueError("A statement can cover at most 12 months after it was submitted")
        return self


class DdsWithdraw(BaseModel):
    reason: str = Field(min_length=3, max_length=2000)


class DdsAllocationCreate(BaseModel):
    shipment_id: str = Field(min_length=1, max_length=64)
    # Defaults to the shipment's net mass, less anything already counted
    # against other statements.
    quantity_kg: float | None = Field(default=None, gt=0, le=1_000_000_000)


class DdsAllocationRelease(BaseModel):
    reason: str = Field(min_length=3, max_length=2000)


class DdsAllocationOut(BaseModel):
    id: str
    shipment_id: str
    shipment_reference: str | None
    shipment_declaration_id: str
    declaration_version: int | None
    quantity_kg: float
    created_by_name: str | None
    created_at: datetime
    released_at: datetime | None
    released_by_name: str | None
    released_reason: str | None


class DdsStatementOut(BaseModel):
    id: str
    reference_number: str
    verification_number: str | None
    operator_name: str | None
    operator_role: OperatorRole
    commodity: str
    declared_quantity_kg: float
    allocated_kg: float
    remaining_kg: float
    submitted_on: date
    covers_until: date
    days_left: int
    state: StatementState
    shipment_count: int
    notes: str | None
    created_by_name: str | None
    created_at: datetime
    withdrawn_at: datetime | None
    withdrawn_by_name: str | None
    withdrawn_reason: str | None


class DdsStatementDetail(DdsStatementOut):
    allocations: list[DdsAllocationOut]
