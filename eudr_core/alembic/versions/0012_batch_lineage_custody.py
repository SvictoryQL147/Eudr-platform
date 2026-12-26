"""Batch transformations (split, merge, processing loss) and custody
transfers between companies.

Transformations
- A transformation fully consumes its input batches and creates output
  batches. Mass balance is exact: inputs = outputs + recorded loss, and the
  loss can't be negative, so no volume appears from nowhere.
- Each output batch gets batch_inputs rows pointing at the original
  collection events, with kilos attributed in proportion
  (derived_from_batch_id set). The traceability walk shipment -> batch ->
  collection -> farm is therefore unchanged for derived batches.
- Derived rows never count against a collection's unbatched kilos.

Custody transfers
- A company proposes a whole batch to a company it supplies (an active
  supplier-buyer link). The batch is locked until the receiver accepts,
  rejects, or the sender cancels. On acceptance the receiver weighs it:
  receiving more than was sent is refused; less is recorded as a transit
  loss transformation and the receiver owns the remaining batch.

batches gains status (open | consumed | in_transfer), a label and an
origin. Only open batches can ship, transform or transfer. Existing
batches become open with origin 'collections'.

New rows are never deleted. Downgrading drops the new tables and columns;
any derived batch_inputs rows would then look like ordinary allocations, so
don't downgrade a database where transformations were recorded.

Revision ID: 0012_batch_lineage_custody
"""
from alembic import op

revision = "0012_batch_lineage_custody"
down_revision = "0011_shipment_grants"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE batches
            ADD COLUMN IF NOT EXISTS status VARCHAR(16) NOT NULL DEFAULT 'open',
            ADD COLUMN IF NOT EXISTS label VARCHAR(64),
            ADD COLUMN IF NOT EXISTS origin VARCHAR(16) NOT NULL DEFAULT 'collections';
        DO $$ BEGIN
            ALTER TABLE batches ADD CONSTRAINT ck_batches_status CHECK (status IN ('open', 'consumed', 'in_transfer'));
        EXCEPTION WHEN duplicate_object THEN NULL; END $$;
        DO $$ BEGIN
            ALTER TABLE batches ADD CONSTRAINT ck_batches_origin CHECK (origin IN ('collections', 'transformation', 'transfer'));
        EXCEPTION WHEN duplicate_object THEN NULL; END $$;

        ALTER TABLE batch_inputs ADD COLUMN IF NOT EXISTS derived_from_batch_id UUID REFERENCES batches(id);
        CREATE INDEX IF NOT EXISTS ix_batch_inputs_original ON batch_inputs (collection_event_id)
            WHERE derived_from_batch_id IS NULL;

        CREATE TABLE IF NOT EXISTS batch_transformations (
            id UUID PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id),
            kind VARCHAR(16) NOT NULL,
            input_kg NUMERIC(14,3) NOT NULL,
            output_kg NUMERIC(14,3) NOT NULL,
            loss_kg NUMERIC(14,3) NOT NULL DEFAULT 0,
            note TEXT,
            created_by_user_id UUID REFERENCES users(id),
            created_by_name VARCHAR(255) NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ck_transformations_kind CHECK (kind IN ('split', 'merge', 'process', 'transit_loss')),
            CONSTRAINT ck_transformations_loss CHECK (loss_kg >= 0),
            CONSTRAINT ck_transformations_balance CHECK (abs(input_kg - output_kg - loss_kg) < 0.001)
        );
        CREATE INDEX IF NOT EXISTS ix_transformations_org ON batch_transformations (organization_id);

        CREATE TABLE IF NOT EXISTS batch_lineage (
            id UUID PRIMARY KEY,
            transformation_id UUID NOT NULL REFERENCES batch_transformations(id),
            batch_id UUID NOT NULL REFERENCES batches(id),
            role VARCHAR(8) NOT NULL,
            quantity_kg NUMERIC(14,3) NOT NULL,
            CONSTRAINT ck_lineage_role CHECK (role IN ('input', 'output')),
            CONSTRAINT ck_lineage_qty CHECK (quantity_kg > 0)
        );
        CREATE INDEX IF NOT EXISTS ix_lineage_batch ON batch_lineage (batch_id);
        CREATE INDEX IF NOT EXISTS ix_lineage_transformation ON batch_lineage (transformation_id);
        -- A batch is consumed once and produced once.
        CREATE UNIQUE INDEX IF NOT EXISTS uq_lineage_once ON batch_lineage (batch_id, role);

        CREATE TABLE IF NOT EXISTS custody_transfers (
            id UUID PRIMARY KEY,
            batch_id UUID NOT NULL REFERENCES batches(id),
            from_organization_id UUID NOT NULL REFERENCES organizations(id),
            to_organization_id UUID NOT NULL REFERENCES organizations(id),
            relationship_id UUID NOT NULL REFERENCES organization_relationships(id),
            sent_kg NUMERIC(14,3) NOT NULL,
            received_kg NUMERIC(14,3),
            status VARCHAR(12) NOT NULL DEFAULT 'proposed',
            note TEXT,
            proposed_by_name VARCHAR(255) NOT NULL,
            proposed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            responded_by_name VARCHAR(255),
            responded_at TIMESTAMPTZ,
            response_note TEXT,
            received_batch_id UUID REFERENCES batches(id),
            CONSTRAINT ck_transfers_status CHECK (status IN ('proposed', 'accepted', 'rejected', 'cancelled')),
            CONSTRAINT ck_transfers_distinct CHECK (from_organization_id <> to_organization_id),
            CONSTRAINT ck_transfers_sent CHECK (sent_kg > 0),
            CONSTRAINT ck_transfers_received CHECK (received_kg IS NULL OR (received_kg > 0 AND received_kg <= sent_kg + 0.001))
        );
        CREATE INDEX IF NOT EXISTS ix_transfers_from ON custody_transfers (from_organization_id);
        CREATE INDEX IF NOT EXISTS ix_transfers_to ON custody_transfers (to_organization_id);
        CREATE UNIQUE INDEX IF NOT EXISTS uq_transfers_open ON custody_transfers (batch_id) WHERE status = 'proposed';

        CREATE OR REPLACE FUNCTION custody_no_delete() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'Custody and lineage records are kept for the record';
        END; $$ LANGUAGE plpgsql;
        DROP TRIGGER IF EXISTS batch_transformations_no_delete ON batch_transformations;
        CREATE TRIGGER batch_transformations_no_delete BEFORE DELETE ON batch_transformations
            FOR EACH ROW EXECUTE FUNCTION custody_no_delete();
        DROP TRIGGER IF EXISTS batch_lineage_no_delete ON batch_lineage;
        CREATE TRIGGER batch_lineage_no_delete BEFORE DELETE ON batch_lineage
            FOR EACH ROW EXECUTE FUNCTION custody_no_delete();
        DROP TRIGGER IF EXISTS custody_transfers_no_delete ON custody_transfers;
        CREATE TRIGGER custody_transfers_no_delete BEFORE DELETE ON custody_transfers
            FOR EACH ROW EXECUTE FUNCTION custody_no_delete();
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP TABLE IF EXISTS custody_transfers;
        DROP TABLE IF EXISTS batch_lineage;
        DROP TABLE IF EXISTS batch_transformations;
        DROP FUNCTION IF EXISTS custody_no_delete();
        DROP INDEX IF EXISTS ix_batch_inputs_original;
        ALTER TABLE batch_inputs DROP COLUMN IF EXISTS derived_from_batch_id;
        ALTER TABLE batches
            DROP CONSTRAINT IF EXISTS ck_batches_status,
            DROP CONSTRAINT IF EXISTS ck_batches_origin,
            DROP COLUMN IF EXISTS status,
            DROP COLUMN IF EXISTS label,
            DROP COLUMN IF EXISTS origin;
        """
    )
