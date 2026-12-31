"""Retain existing records, with selection disabled until configured."""
from alembic import op
import sqlalchemy as sa

revision = "0015_management"
down_revision = "0014_publication_language"

tables = ("organizations", "exams", "sports_events", "digital_products", "publications")


def upgrade():
    for table in tables:
        op.add_column(table, sa.Column("archived", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("exams", sa.Column("revision", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("sports_registrations", sa.Column("withdrawn", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("questions", sa.Column("translations", sa.JSON()))
    op.add_column("exams", sa.Column("selection", sa.JSON()))
    op.add_column("publications", sa.Column("replaces", sa.Integer()))
    op.add_column("organizations", sa.Column("review_history", sa.JSON()))


def downgrade():
    op.drop_column("organizations", "review_history")
    op.drop_column("publications", "replaces")
    op.drop_column("sports_registrations", "withdrawn")
    op.drop_column("questions", "translations")
    op.drop_column("exams", "selection")
    op.drop_column("exams", "revision")
    for table in tables:
        op.drop_column(table, "archived")
