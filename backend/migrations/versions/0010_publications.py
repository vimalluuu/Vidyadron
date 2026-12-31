"""Admin-managed public materials."""
from alembic import op
import sqlalchemy as sa

revision = "0010_publications"
down_revision = "0009_learning"


def upgrade():
    op.create_table("publications",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("kind", sa.String(24), nullable=False),
        sa.Column("title", sa.String(100), nullable=False),
        sa.Column("description", sa.String(500), nullable=False),
        sa.Column("asset", sa.String(64)),
        sa.Column("published", sa.Boolean, nullable=False),
    )


def downgrade():
    op.drop_table("publications")
