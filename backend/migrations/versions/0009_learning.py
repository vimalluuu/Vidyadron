"""Optional solution review, exam schedules and opt-in school results."""
from alembic import op
import sqlalchemy as sa

revision = "0009_learning"
down_revision = "0008_rankings"


def upgrade():
    op.add_column("student_profiles", sa.Column("share_school_results", sa.Boolean, nullable=False, server_default="false"))
    op.add_column("exams", sa.Column("schedule", sa.String(160), nullable=False, server_default=""))
    op.add_column("exams", sa.Column("show_solutions", sa.Boolean, nullable=False, server_default="false"))
    op.add_column("questions", sa.Column("source", sa.String(200), nullable=False, server_default=""))
    op.add_column("questions", sa.Column("explanation", sa.Text, nullable=False, server_default=""))


def downgrade():
    op.drop_column("questions", "explanation")
    op.drop_column("questions", "source")
    op.drop_column("exams", "show_solutions")
    op.drop_column("exams", "schedule")
    op.drop_column("student_profiles", "share_school_results")
