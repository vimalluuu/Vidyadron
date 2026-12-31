"""Optional regional rankings, scholar nominations and revocable sessions."""
from alembic import op
import sqlalchemy as sa

revision = "0008_rankings"
down_revision = "0007_home"


def upgrade():
    op.add_column("users", sa.Column("session_version", sa.Integer, nullable=False, server_default="0"))
    op.add_column("student_profiles", sa.Column("state", sa.String(64)))
    op.create_table(
        "scholar_nominations",
        sa.Column("exam_id", sa.Integer, sa.ForeignKey("exams.id"), primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("nominated_by", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
    )


def downgrade():
    op.drop_table("scholar_nominations")
    op.drop_column("student_profiles", "state")
    op.drop_column("users", "session_version")
