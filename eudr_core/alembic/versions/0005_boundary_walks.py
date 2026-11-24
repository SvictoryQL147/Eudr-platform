"""WalkProof boundary walks on Ala Trace's own farms.

Revision ID: 0005_boundary_walks
"""
from alembic import op

revision = "0005_boundary_walks"
down_revision = "0004_declarations_waivers"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS boundary_walks (
            id UUID PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id),
            farm_id UUID NOT NULL REFERENCES farms(id),
            agent_user_id VARCHAR(64),
            recorded_by_name VARCHAR(255),
            source VARCHAR(32) NOT NULL,
            started_at TIMESTAMPTZ,
            ended_at TIMESTAMPTZ,
            point_count INTEGER NOT NULL,
            track JSON NOT NULL,
            polygon_hash VARCHAR(64) NOT NULL,
            verdict VARCHAR(32) NOT NULL,
            summary TEXT NOT NULL,
            overlap_ratio DOUBLE PRECISION NOT NULL,
            closure_gap_m DOUBLE PRECISION NOT NULL,
            mean_deviation_m DOUBLE PRECISION NOT NULL,
            perimeter_coverage DOUBLE PRECISION NOT NULL,
            walked_distance_m DOUBLE PRECISION NOT NULL,
            duration_s DOUBLE PRECISION,
            median_accuracy_m DOUBLE PRECISION,
            mock_location BOOLEAN,
            step_count INTEGER,
            checks JSON NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        CREATE INDEX IF NOT EXISTS ix_boundary_walks_farm_id ON boundary_walks(farm_id);
        CREATE INDEX IF NOT EXISTS ix_boundary_walks_organization_id ON boundary_walks(organization_id);
        CREATE INDEX IF NOT EXISTS ix_boundary_walks_verdict ON boundary_walks(verdict);

        -- A walk is evidence: never edited or deleted. Walk again instead.
        CREATE OR REPLACE FUNCTION boundary_walks_immutable() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'boundary walks cannot be changed or deleted; record a new walk instead';
        END;
        $$ LANGUAGE plpgsql;
        DROP TRIGGER IF EXISTS boundary_walks_immutable ON boundary_walks;
        CREATE TRIGGER boundary_walks_immutable BEFORE UPDATE OR DELETE ON boundary_walks
            FOR EACH ROW EXECUTE FUNCTION boundary_walks_immutable();
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP TABLE IF EXISTS boundary_walks;
        DROP FUNCTION IF EXISTS boundary_walks_immutable();
        """
    )
