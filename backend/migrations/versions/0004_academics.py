"""Track individual and institutional exam registrations."""
import sqlalchemy as sa
from alembic import op

revision = "0004_academics"
down_revision = "0003_consent"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "exam_registrations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("exam_id", sa.Integer(), sa.ForeignKey("exams.id"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("school_id", sa.Integer(), sa.ForeignKey("organizations.id")),
        sa.UniqueConstraint("exam_id", "user_id", name="uq_exam_student"),
    )


def downgrade() -> None:
    op.drop_table("exam_registrations")
