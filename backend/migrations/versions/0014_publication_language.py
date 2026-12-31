"""Existing materials remain visible in all languages."""
from alembic import op
import sqlalchemy as sa

revision = "0014_publication_language"
down_revision = "0013_state_guides"


def upgrade():
    op.add_column("publications", sa.Column("language", sa.String(2)))


def downgrade():
    op.drop_column("publications", "language")
