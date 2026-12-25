"""What a buyer may see: one grant per shipment and buyer organisation.

A grant lets a connected buyer open one declared shipment's frozen evidence
pack from their own account. It needs an active supplier-buyer link and is
revoked when the supplier withdraws it or the link ends. Producer names and
farmer-linked documents stay hidden unless the supplier turns them on.
Rows are never deleted, so who could see what, and when, stays on record.

New table only; nothing existing changes.

Revision ID: 0011_shipment_grants
"""
from alembic import op

revision = "0011_shipment_grants"
down_revision = "0010_organization_relationships"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS shipment_grants (
            id UUID PRIMARY KEY,
            supplier_organization_id UUID NOT NULL REFERENCES organizations(id),
            buyer_organization_id UUID NOT NULL REFERENCES organizations(id),
            relationship_id UUID NOT NULL REFERENCES organization_relationships(id),
            shipment_id UUID NOT NULL REFERENCES shipments(id),
            include_documents BOOLEAN NOT NULL DEFAULT true,
            show_producer_names BOOLEAN NOT NULL DEFAULT false,
            source_share_id UUID REFERENCES shipment_shares(id),
            granted_by_name VARCHAR(255) NOT NULL,
            granted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            revoked_at TIMESTAMPTZ,
            revoked_by_name VARCHAR(255),
            revoke_reason TEXT,
            view_count INTEGER NOT NULL DEFAULT 0,
            last_viewed_at TIMESTAMPTZ,
            buyer_dds_reference VARCHAR(64),
            buyer_dds_verification_number VARCHAR(64),
            buyer_submitted_at TIMESTAMPTZ,
            buyer_submitted_by_name VARCHAR(255),
            CONSTRAINT ck_grants_distinct CHECK (supplier_organization_id <> buyer_organization_id)
        );
        CREATE INDEX IF NOT EXISTS ix_grants_buyer ON shipment_grants (buyer_organization_id) WHERE revoked_at IS NULL;
        CREATE INDEX IF NOT EXISTS ix_grants_shipment ON shipment_grants (shipment_id);
        CREATE INDEX IF NOT EXISTS ix_grants_relationship ON shipment_grants (relationship_id) WHERE revoked_at IS NULL;
        CREATE UNIQUE INDEX IF NOT EXISTS uq_grants_live ON shipment_grants (shipment_id, buyer_organization_id)
            WHERE revoked_at IS NULL;

        CREATE OR REPLACE FUNCTION shipment_grants_no_delete() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'Grants are kept for the record; revoke them instead of deleting';
        END; $$ LANGUAGE plpgsql;
        DROP TRIGGER IF EXISTS shipment_grants_no_delete ON shipment_grants;
        CREATE TRIGGER shipment_grants_no_delete BEFORE DELETE ON shipment_grants
            FOR EACH ROW EXECUTE FUNCTION shipment_grants_no_delete();
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP TABLE IF EXISTS shipment_grants;
        DROP FUNCTION IF EXISTS shipment_grants_no_delete();
        """
    )
