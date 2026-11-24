from app.config import Settings
from app.services.rules.base import Finding
from app.services.rules.context import AssessmentContext


def missing_farmer_id_document(ctx: AssessmentContext, settings: Settings) -> list[Finding]:
    return [
        Finding(
            rule_id="farmer.missing_id_document",
            severity="high",
            title="Farmer has no identity document on file",
            message=f"Farmer {farmer.id} has no national ID recorded.",
            remediation="Collect and record the farmer's national ID number.",
            entity_type="farmer",
            entity_id=farmer.id,
        )
        for farmer in ctx.farmers.values()
        if not farmer.has_national_id
    ]


def missing_farmer_contact_info(ctx: AssessmentContext, settings: Settings) -> list[Finding]:
    return [
        Finding(
            rule_id="farmer.missing_contact_info",
            severity="low",
            title="Farmer has no phone number on file",
            message=f"Farmer {farmer.id} has no phone number recorded.",
            remediation="Collect a phone number for follow-up and verification calls.",
            entity_type="farmer",
            entity_id=farmer.id,
        )
        for farmer in ctx.farmers.values()
        if not farmer.has_phone_number
    ]


def missing_land_tenure_evidence(ctx: AssessmentContext, settings: Settings) -> list[Finding]:
    """EUDR Article 3(b): the cocoa must be produced legally, which includes
    the farmer's right to use the land. Each farmer needs a land title or
    tenure document on file: a certificate of occupancy, a customary land
    agreement or a letter from the community head all count."""
    return [
        Finding(
            rule_id="farmer.missing_land_tenure",
            severity="high",
            title="No proof of land rights on file",
            message=f"Farmer {farmer.id} has no land title or tenure document.",
            remediation=(
                "Upload a land title or tenure document for this farmer: a certificate of occupancy, "
                "a customary land agreement, or a signed letter from the community head."
            ),
            entity_type="farmer",
            entity_id=farmer.id,
        )
        for farmer in ctx.farmers.values()
        if not any(d.document_type == "land_title" for d in ctx.documents_for("farmer", farmer.id))
    ]


RULES = [missing_farmer_id_document, missing_farmer_contact_info, missing_land_tenure_evidence]
