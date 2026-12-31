"""Class and state filters for exam notices."""
from alembic import op
import sqlalchemy as sa

revision = "0013_state_guides"
down_revision = "0012_attempts"


def upgrade():
    op.add_column("publications", sa.Column("exam_info", sa.JSON))


def downgrade():
    op.drop_column("publications", "exam_info")
