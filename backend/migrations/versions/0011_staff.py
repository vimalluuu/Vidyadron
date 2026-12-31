"""Review staff applications before granting access."""
from alembic import op
import sqlalchemy as sa

revision = "0011_staff"
down_revision = "0010_publications"


def upgrade():
    op.add_column("organizations", sa.Column("staff_application", sa.Boolean, nullable=False, server_default="false"))
    op.add_column("organizations", sa.Column("reviewed_by", sa.Integer, sa.ForeignKey("users.id")))
    op.add_column("organizations", sa.Column("reviewed_at", sa.DateTime(timezone=True)))


def downgrade():
    op.drop_column("organizations", "reviewed_at")
    op.drop_column("organizations", "reviewed_by")
    op.drop_column("organizations", "staff_application")
