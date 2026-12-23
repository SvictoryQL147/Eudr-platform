"""Add organisation memberships and backfill existing users.

Revision ID: 0008_organization_memberships
"""
from alembic import op

revision = "0008_organization_memberships"
down_revision = "0007_consent_import_offline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS organization_memberships (
            id UUID PRIMARY KEY,
            user_id UUID NOT NULL REFERENCES users(id),
            organization_id UUID NOT NULL REFERENCES organizations(id),
            role VARCHAR(32) NOT NULL,
            status VARCHAR(24) NOT NULL DEFAULT 'active',
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ck_organization_memberships_role CHECK (
                role IN ('admin', 'compliance_reviewer', 'field_agent', 'exporter_staff')
            ),
            CONSTRAINT ck_organization_memberships_status CHECK (
                status IN ('active', 'invited', 'suspended', 'revoked')
            ),
            CONSTRAINT uq_organization_memberships_user_org UNIQUE (user_id, organization_id)
        );
        CREATE INDEX IF NOT EXISTS ix_organization_memberships_user_id
            ON organization_memberships(user_id);
        CREATE INDEX IF NOT EXISTS ix_organization_memberships_organization_id
            ON organization_memberships(organization_id);

        INSERT INTO organization_memberships
            (id, user_id, organization_id, role, status)
        SELECT gen_random_uuid(), u.id, u.organization_id, u.role::text, 'active'
        FROM users u
        WHERE NOT EXISTS (
            SELECT 1 FROM organization_memberships m
            WHERE m.user_id = u.id AND m.organization_id = u.organization_id
        );
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP INDEX IF EXISTS ix_organization_memberships_organization_id;
        DROP INDEX IF EXISTS ix_organization_memberships_user_id;
        DROP TABLE IF EXISTS organization_memberships;
        """
    )
