"""Organisation profiles and supplier-buyer relationships.

- organizations gains a type (exporter, cooperative, importer...), a country
  and a verification status. Verification is set by the platform team only;
  it says the company was checked, not that anything is EUDR compliant.
- organization_relationships: one organisation supplying another. Either
  side invites the other by email; the invitation names which side the
  invitee will be on. A relationship moves invited -> active (accepted) or
  declined / cancelled, and active -> ended. Rows are never deleted, so the
  history of who worked with whom stays.

A relationship alone shares no records. What a buyer may see is granted
separately (next migration).

Only adds columns with defaults and a new table; nothing existing changes.

Revision ID: 0010_organization_relationships
"""
from alembic import op

revision = "0010_organization_relationships"
down_revision = "0009_dds_statements"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE organizations
            ADD COLUMN IF NOT EXISTS organization_type VARCHAR(24) NOT NULL DEFAULT 'exporter',
            ADD COLUMN IF NOT EXISTS country_code VARCHAR(2),
            ADD COLUMN IF NOT EXISTS verification_status VARCHAR(16) NOT NULL DEFAULT 'unverified';

        DO $$ BEGIN
            ALTER TABLE organizations ADD CONSTRAINT ck_organizations_type CHECK (
                organization_type IN ('exporter', 'cooperative', 'aggregator', 'processor', 'importer', 'trader', 'other'));
        EXCEPTION WHEN duplicate_object THEN NULL; END $$;
        DO $$ BEGIN
            ALTER TABLE organizations ADD CONSTRAINT ck_organizations_verification CHECK (
                verification_status IN ('unverified', 'pending', 'verified', 'rejected'));
        EXCEPTION WHEN duplicate_object THEN NULL; END $$;
        DO $$ BEGIN
            ALTER TABLE organizations ADD CONSTRAINT ck_organizations_country CHECK (
                country_code IS NULL OR country_code ~ '^[A-Z]{2}$');
        EXCEPTION WHEN duplicate_object THEN NULL; END $$;

        CREATE TABLE IF NOT EXISTS organization_relationships (
            id UUID PRIMARY KEY,
            supplier_organization_id UUID REFERENCES organizations(id),
            buyer_organization_id UUID REFERENCES organizations(id),
            -- The organisation that sent the invitation; the other side is
            -- filled in when someone accepts on behalf of their organisation.
            inviter_organization_id UUID NOT NULL REFERENCES organizations(id),
            invitee_side VARCHAR(8) NOT NULL,
            invite_email VARCHAR(255) NOT NULL,
            invite_token_hash VARCHAR(64),
            invite_expires_at TIMESTAMPTZ,
            commodities TEXT[] NOT NULL DEFAULT '{}',
            message TEXT,
            status VARCHAR(12) NOT NULL DEFAULT 'invited',
            invited_by_user_id UUID REFERENCES users(id),
            invited_by_name VARCHAR(255) NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            responded_at TIMESTAMPTZ,
            responded_by_name VARCHAR(255),
            ended_at TIMESTAMPTZ,
            ended_by_name VARCHAR(255),
            end_reason TEXT,
            CONSTRAINT ck_relationships_side CHECK (invitee_side IN ('supplier', 'buyer')),
            CONSTRAINT ck_relationships_status CHECK (status IN ('invited', 'active', 'declined', 'cancelled', 'ended')),
            CONSTRAINT ck_relationships_distinct CHECK (supplier_organization_id IS NULL OR buyer_organization_id IS NULL
                                                        OR supplier_organization_id <> buyer_organization_id),
            CONSTRAINT ck_relationships_complete CHECK (status IN ('invited', 'declined', 'cancelled')
                OR (supplier_organization_id IS NOT NULL AND buyer_organization_id IS NOT NULL))
        );
        CREATE INDEX IF NOT EXISTS ix_relationships_supplier ON organization_relationships (supplier_organization_id);
        CREATE INDEX IF NOT EXISTS ix_relationships_buyer ON organization_relationships (buyer_organization_id);
        CREATE INDEX IF NOT EXISTS ix_relationships_email ON organization_relationships (lower(invite_email)) WHERE status = 'invited';
        CREATE UNIQUE INDEX IF NOT EXISTS uq_relationships_token ON organization_relationships (invite_token_hash)
            WHERE invite_token_hash IS NOT NULL;
        -- One active link per supplier and buyer.
        CREATE UNIQUE INDEX IF NOT EXISTS uq_relationships_active ON organization_relationships
            (supplier_organization_id, buyer_organization_id) WHERE status = 'active';

        CREATE OR REPLACE FUNCTION organization_relationships_no_delete() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'Relationships are kept for the record; end them instead of deleting';
        END; $$ LANGUAGE plpgsql;
        DROP TRIGGER IF EXISTS organization_relationships_no_delete ON organization_relationships;
        CREATE TRIGGER organization_relationships_no_delete BEFORE DELETE ON organization_relationships
            FOR EACH ROW EXECUTE FUNCTION organization_relationships_no_delete();
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP TABLE IF EXISTS organization_relationships;
        DROP FUNCTION IF EXISTS organization_relationships_no_delete();
        ALTER TABLE organizations
            DROP CONSTRAINT IF EXISTS ck_organizations_type,
            DROP CONSTRAINT IF EXISTS ck_organizations_verification,
            DROP CONSTRAINT IF EXISTS ck_organizations_country,
            DROP COLUMN IF EXISTS organization_type,
            DROP COLUMN IF EXISTS country_code,
            DROP COLUMN IF EXISTS verification_status;
        """
    )
