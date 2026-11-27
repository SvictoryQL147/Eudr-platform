"""Risk assessment records and buyer share links.

Revision ID: 0006_risk_and_sharing
"""
from alembic import op

revision = "0006_risk_and_sharing"
down_revision = "0005_boundary_walks"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS shipment_risk_assessments (
            id UUID PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id),
            shipment_id UUID NOT NULL REFERENCES shipments(id),
            version INTEGER NOT NULL,
            country_risk VARCHAR(16) NOT NULL,
            risks JSON NOT NULL,
            mitigation JSON NOT NULL,
            conclusion VARCHAR(32) NOT NULL,
            summary TEXT NOT NULL,
            assessed_by_user_id VARCHAR(64),
            assessed_by_name VARCHAR(255),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            UNIQUE (shipment_id, version)
        );
        CREATE INDEX IF NOT EXISTS ix_shipment_risk_assessments_shipment_id ON shipment_risk_assessments(shipment_id);
        CREATE INDEX IF NOT EXISTS ix_shipment_risk_assessments_organization_id ON shipment_risk_assessments(organization_id);

        -- A signed risk assessment is a record: never edited or deleted.
        CREATE OR REPLACE FUNCTION shipment_risk_assessments_immutable() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'risk assessments cannot be changed or deleted; save a new version instead';
        END;
        $$ LANGUAGE plpgsql;
        DROP TRIGGER IF EXISTS shipment_risk_assessments_immutable ON shipment_risk_assessments;
        CREATE TRIGGER shipment_risk_assessments_immutable BEFORE UPDATE OR DELETE ON shipment_risk_assessments
            FOR EACH ROW EXECUTE FUNCTION shipment_risk_assessments_immutable();

        CREATE TABLE IF NOT EXISTS shipment_shares (
            id UUID PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id),
            shipment_id UUID NOT NULL REFERENCES shipments(id),
            declaration_id UUID NOT NULL REFERENCES shipment_declarations(id),
            token_hash VARCHAR(64) NOT NULL UNIQUE,
            recipient_name VARCHAR(255) NOT NULL,
            recipient_email VARCHAR(255),
            created_by_name VARCHAR(255),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            expires_at TIMESTAMPTZ NOT NULL,
            revoked_at TIMESTAMPTZ,
            view_count INTEGER NOT NULL DEFAULT 0,
            last_viewed_at TIMESTAMPTZ,
            buyer_company VARCHAR(255),
            buyer_dds_reference VARCHAR(64),
            buyer_dds_verification_number VARCHAR(64),
            buyer_submitted_at TIMESTAMPTZ
        );
        CREATE INDEX IF NOT EXISTS ix_shipment_shares_shipment_id ON shipment_shares(shipment_id);
        CREATE INDEX IF NOT EXISTS ix_shipment_shares_organization_id ON shipment_shares(organization_id);
        CREATE INDEX IF NOT EXISTS ix_shipment_shares_declaration_id ON shipment_shares(declaration_id);

        -- Share links are kept (revoke instead of delete).
        CREATE OR REPLACE FUNCTION shipment_shares_no_delete() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'share links cannot be deleted; revoke them instead';
        END;
        $$ LANGUAGE plpgsql;
        DROP TRIGGER IF EXISTS shipment_shares_no_delete ON shipment_shares;
        CREATE TRIGGER shipment_shares_no_delete BEFORE DELETE ON shipment_shares
            FOR EACH ROW EXECUTE FUNCTION shipment_shares_no_delete();
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP TABLE IF EXISTS shipment_shares;
        DROP TABLE IF EXISTS shipment_risk_assessments;
        DROP FUNCTION IF EXISTS shipment_shares_no_delete();
        DROP FUNCTION IF EXISTS shipment_risk_assessments_immutable();
        """
    )
