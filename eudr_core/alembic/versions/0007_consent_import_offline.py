"""Farmer consent, removal of personal data, and references for imports and
offline sync.

- farmers: consent (when, how, who recorded it), consent withdrawal, and
  anonymised_at once a farmer's personal details have been removed.
- farmers, farms, boundary_walks: client_ref, the id a phone gives a record
  it created offline, so a sync sent twice never makes duplicates.
- farmers, farms: external_ref, the customer's own code (from an import),
  so re-importing the same file skips rows already in.

Revision ID: 0007_consent_import_offline
"""
from alembic import op

revision = "0007_consent_import_offline"
down_revision = "0006_risk_and_sharing"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE farmers ADD COLUMN IF NOT EXISTS consent_given_at TIMESTAMPTZ;
        ALTER TABLE farmers ADD COLUMN IF NOT EXISTS consent_method VARCHAR(32);
        ALTER TABLE farmers ADD COLUMN IF NOT EXISTS consent_recorded_by_name VARCHAR(255);
        ALTER TABLE farmers ADD COLUMN IF NOT EXISTS consent_withdrawn_at TIMESTAMPTZ;
        ALTER TABLE farmers ADD COLUMN IF NOT EXISTS anonymised_at TIMESTAMPTZ;
        ALTER TABLE farmers ADD COLUMN IF NOT EXISTS client_ref VARCHAR(64);
        ALTER TABLE farmers ADD COLUMN IF NOT EXISTS external_ref VARCHAR(128);
        ALTER TABLE farms ADD COLUMN IF NOT EXISTS client_ref VARCHAR(64);
        ALTER TABLE farms ADD COLUMN IF NOT EXISTS external_ref VARCHAR(128);
        ALTER TABLE boundary_walks ADD COLUMN IF NOT EXISTS client_ref VARCHAR(64);

        CREATE UNIQUE INDEX IF NOT EXISTS uq_farmers_org_client_ref ON farmers(organization_id, client_ref) WHERE client_ref IS NOT NULL;
        CREATE UNIQUE INDEX IF NOT EXISTS uq_farmers_org_external_ref ON farmers(organization_id, external_ref) WHERE external_ref IS NOT NULL;
        CREATE UNIQUE INDEX IF NOT EXISTS uq_farms_org_client_ref ON farms(organization_id, client_ref) WHERE client_ref IS NOT NULL;
        CREATE UNIQUE INDEX IF NOT EXISTS uq_farms_org_external_ref ON farms(organization_id, external_ref) WHERE external_ref IS NOT NULL;
        CREATE UNIQUE INDEX IF NOT EXISTS uq_boundary_walks_org_client_ref ON boundary_walks(organization_id, client_ref) WHERE client_ref IS NOT NULL;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP INDEX IF EXISTS uq_boundary_walks_org_client_ref;
        DROP INDEX IF EXISTS uq_farms_org_external_ref;
        DROP INDEX IF EXISTS uq_farms_org_client_ref;
        DROP INDEX IF EXISTS uq_farmers_org_external_ref;
        DROP INDEX IF EXISTS uq_farmers_org_client_ref;
        ALTER TABLE boundary_walks DROP COLUMN IF EXISTS client_ref;
        ALTER TABLE farms DROP COLUMN IF EXISTS external_ref;
        ALTER TABLE farms DROP COLUMN IF EXISTS client_ref;
        ALTER TABLE farmers DROP COLUMN IF EXISTS external_ref;
        ALTER TABLE farmers DROP COLUMN IF EXISTS client_ref;
        ALTER TABLE farmers DROP COLUMN IF EXISTS anonymised_at;
        ALTER TABLE farmers DROP COLUMN IF EXISTS consent_withdrawn_at;
        ALTER TABLE farmers DROP COLUMN IF EXISTS consent_recorded_by_name;
        ALTER TABLE farmers DROP COLUMN IF EXISTS consent_method;
        ALTER TABLE farmers DROP COLUMN IF EXISTS consent_given_at;
        """
    )
