"""Integrity fixes: a batch can be in only one shipment (enforced by the
database, not just the API), and a spatial index for the duplicate-plot check.

Revision ID: 0003_integrity
"""
from alembic import op

revision = "0003_integrity"
down_revision = "0002_phase1_security"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE INDEX IF NOT EXISTS ix_farms_polygon_gist ON farms USING GIST (polygon)")
    # Only add the unique rule if existing data already satisfies it; if a
    # batch is somehow in two shipments, print a notice instead of failing
    # the whole migration, so you can fix the data and run it again.
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT batch_id FROM shipment_batches GROUP BY batch_id HAVING COUNT(*) > 1) THEN
                RAISE NOTICE 'Some batches are in more than one shipment; unique index on shipment_batches(batch_id) NOT created. Fix the data and re-run.';
            ELSE
                CREATE UNIQUE INDEX IF NOT EXISTS uq_shipment_batches_batch_id ON shipment_batches(batch_id);
            END IF;
        END $$;
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_shipment_batches_batch_id")
    op.execute("DROP INDEX IF EXISTS ix_farms_polygon_gist")
