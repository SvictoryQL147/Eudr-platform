"""Due diligence statements that cover many declared shipments.

One DDS filed in the EU Information System can cover several shipments and
batches, up to the quantity (net mass, kg) it declares and for no more than
12 months after it was submitted (Commission EUDR FAQ 5.19). Until now a DDS
reference could only be written onto one shipment declaration at a time.

- dds_statements: a statement's reference and verification numbers, who filed
  it (usually the EU importer), the commodity, the quantity it declares and the
  period it covers. Withdrawing keeps the row.
- dds_allocations: which shipment declarations count against a statement, and
  how many kg each uses. Releasing an allocation keeps the row (released_at),
  so the history of what was counted against a statement is never lost.

Only adds tables; nothing existing changes.

Revision ID: 0009_dds_statements
"""
from alembic import op

revision = "0009_dds_statements"
down_revision = "0008_organization_memberships"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS dds_statements (
            id UUID PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id),
            reference_number VARCHAR(64) NOT NULL,
            verification_number VARCHAR(64),
            operator_name VARCHAR(255),
            operator_role VARCHAR(24) NOT NULL DEFAULT 'importer',
            commodity VARCHAR(64) NOT NULL DEFAULT 'cocoa',
            declared_quantity_kg NUMERIC(14, 3) NOT NULL,
            submitted_on DATE NOT NULL,
            covers_until DATE NOT NULL,
            notes TEXT,
            created_by_user_id UUID REFERENCES users(id),
            created_by_name VARCHAR(255),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            withdrawn_at TIMESTAMPTZ,
            withdrawn_by_name VARCHAR(255),
            withdrawn_reason TEXT,
            CONSTRAINT ck_dds_statements_quantity CHECK (declared_quantity_kg > 0),
            CONSTRAINT ck_dds_statements_period CHECK (
                covers_until >= submitted_on AND covers_until <= submitted_on + 365
            ),
            CONSTRAINT ck_dds_statements_operator_role CHECK (
                operator_role IN ('importer', 'exporter', 'trader', 'other')
            ),
            CONSTRAINT uq_dds_statements_org_reference UNIQUE (organization_id, reference_number)
        );
        CREATE INDEX IF NOT EXISTS ix_dds_statements_organization_id ON dds_statements(organization_id);

        CREATE TABLE IF NOT EXISTS dds_allocations (
            id UUID PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id),
            dds_statement_id UUID NOT NULL REFERENCES dds_statements(id),
            shipment_declaration_id UUID NOT NULL REFERENCES shipment_declarations(id),
            shipment_id UUID NOT NULL REFERENCES shipments(id),
            quantity_kg NUMERIC(14, 3) NOT NULL,
            created_by_name VARCHAR(255),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            released_at TIMESTAMPTZ,
            released_by_name VARCHAR(255),
            released_reason TEXT,
            CONSTRAINT ck_dds_allocations_quantity CHECK (quantity_kg > 0)
        );
        CREATE INDEX IF NOT EXISTS ix_dds_allocations_statement ON dds_allocations(dds_statement_id);
        CREATE INDEX IF NOT EXISTS ix_dds_allocations_declaration ON dds_allocations(shipment_declaration_id);
        CREATE INDEX IF NOT EXISTS ix_dds_allocations_shipment ON dds_allocations(shipment_id);
        -- A declaration counts against a statement at most once at a time.
        CREATE UNIQUE INDEX IF NOT EXISTS uq_dds_allocations_live
            ON dds_allocations(dds_statement_id, shipment_declaration_id) WHERE released_at IS NULL;

        -- History is kept: rows are never deleted.
        CREATE OR REPLACE FUNCTION dds_no_delete() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'due diligence statements and their allocations cannot be deleted; withdraw or release them instead';
        END;
        $$ LANGUAGE plpgsql;
        DROP TRIGGER IF EXISTS trg_dds_statements_no_delete ON dds_statements;
        CREATE TRIGGER trg_dds_statements_no_delete BEFORE DELETE ON dds_statements
            FOR EACH ROW EXECUTE FUNCTION dds_no_delete();
        DROP TRIGGER IF EXISTS trg_dds_allocations_no_delete ON dds_allocations;
        CREATE TRIGGER trg_dds_allocations_no_delete BEFORE DELETE ON dds_allocations
            FOR EACH ROW EXECUTE FUNCTION dds_no_delete();
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP TRIGGER IF EXISTS trg_dds_allocations_no_delete ON dds_allocations;
        DROP TRIGGER IF EXISTS trg_dds_statements_no_delete ON dds_statements;
        DROP FUNCTION IF EXISTS dds_no_delete();
        DROP TABLE IF EXISTS dds_allocations;
        DROP TABLE IF EXISTS dds_statements;
        """
    )
