"""Persist in-progress answers and version leaderboard changes."""
from alembic import op
import sqlalchemy as sa

revision = "0012_attempts"
down_revision = "0011_staff"


def upgrade():
    op.add_column("exam_attempts", sa.Column("checkpoint", sa.JSON, nullable=True))
    op.add_column("exams", sa.Column("results_version", sa.Integer, nullable=False, server_default="0"))


def downgrade():
    op.drop_column("exams", "results_version")
    op.drop_column("exam_attempts", "checkpoint")
