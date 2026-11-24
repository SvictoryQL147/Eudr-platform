"""Shipment declarations (frozen evidence for the EU due diligence statement)
and finding waivers.

Revision ID: 0004_declarations_waivers
"""
from alembic import op

revision = "0004_declarations_waivers"
down_revision = "0003_integrity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS shipment_declarations (
            id UUID PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id),
            shipment_id UUID NOT NULL REFERENCES shipments(id),
            version INTEGER NOT NULL,
            declared_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            declared_by_user_id VARCHAR(64),
            declared_by_name VARCHAR(255),
            assessment_id VARCHAR(64),
            readiness_score INTEGER NOT NULL,
            evidence_pack JSON NOT NULL,
            geojson JSON NOT NULL,
            dds_reference VARCHAR(64),
            dds_verification_number VARCHAR(64),
            withdrawn_at TIMESTAMPTZ,
            withdrawn_by_name VARCHAR(255),
            withdrawn_reason TEXT,
            UNIQUE (shipment_id, version)
        );
        CREATE INDEX IF NOT EXISTS ix_shipment_declarations_shipment_id ON shipment_declarations(shipment_id);
        CREATE INDEX IF NOT EXISTS ix_shipment_declarations_organization_id ON shipment_declarations(organization_id);
        -- At most one live (not withdrawn) declaration per shipment.
        CREATE UNIQUE INDEX IF NOT EXISTS uq_shipment_declarations_live
            ON shipment_declarations(shipment_id) WHERE withdrawn_at IS NULL;

        -- Declarations are records of what was declared: never deleted, and the
        -- frozen copy never changes. Only the TRACES numbers and the
        -- withdrawal fields may be filled in later.
        CREATE OR REPLACE FUNCTION shipment_declarations_guard() RETURNS trigger AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION 'shipment declarations cannot be deleted';
            END IF;
            IF NEW.evidence_pack::text IS DISTINCT FROM OLD.evidence_pack::text
               OR NEW.geojson::text IS DISTINCT FROM OLD.geojson::text
               OR NEW.shipment_id IS DISTINCT FROM OLD.shipment_id
               OR NEW.organization_id IS DISTINCT FROM OLD.organization_id
               OR NEW.version IS DISTINCT FROM OLD.version
               OR NEW.declared_at IS DISTINCT FROM OLD.declared_at
               OR NEW.readiness_score IS DISTINCT FROM OLD.readiness_score THEN
                RAISE EXCEPTION 'the frozen part of a shipment declaration cannot be changed';
            END IF;
            IF OLD.withdrawn_at IS NOT NULL THEN
                RAISE EXCEPTION 'a withdrawn declaration cannot be changed';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        DROP TRIGGER IF EXISTS shipment_declarations_guard ON shipment_declarations;
        CREATE TRIGGER shipment_declarations_guard BEFORE UPDATE OR DELETE ON shipment_declarations
            FOR EACH ROW EXECUTE FUNCTION shipment_declarations_guard();

        CREATE TABLE IF NOT EXISTS finding_waivers (
            id UUID PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id),
            shipment_id UUID NOT NULL REFERENCES shipments(id),
            rule_id VARCHAR(128) NOT NULL,
            entity_id VARCHAR(64) NOT NULL,
            reason TEXT NOT NULL,
            waived_by_user_id VARCHAR(64),
            waived_by_name VARCHAR(255),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            revoked_at TIMESTAMPTZ,
            revoked_by_name VARCHAR(255)
        );
        CREATE INDEX IF NOT EXISTS ix_finding_waivers_shipment_id ON finding_waivers(shipment_id);
        CREATE INDEX IF NOT EXISTS ix_finding_waivers_organization_id ON finding_waivers(organization_id);
        CREATE UNIQUE INDEX IF NOT EXISTS uq_finding_waivers_active
            ON finding_waivers(shipment_id, rule_id, entity_id) WHERE revoked_at IS NULL;
        CREATE OR REPLACE FUNCTION finding_waivers_no_delete() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'waivers cannot be deleted; revoke them instead';
        END;
        $$ LANGUAGE plpgsql;
        DROP TRIGGER IF EXISTS finding_waivers_no_delete ON finding_waivers;
        CREATE TRIGGER finding_waivers_no_delete BEFORE DELETE ON finding_waivers
            FOR EACH ROW EXECUTE FUNCTION finding_waivers_no_delete();
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP TABLE IF EXISTS finding_waivers;
        DROP FUNCTION IF EXISTS finding_waivers_no_delete();
        DROP TABLE IF EXISTS shipment_declarations;
        DROP FUNCTION IF EXISTS shipment_declarations_guard();
        """
    )
