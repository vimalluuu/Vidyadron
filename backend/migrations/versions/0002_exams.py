"""Add online and offline exam engine tables.

Revision ID: 0002_exams
Revises: 0001_initial
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0002_exams"
down_revision = "0001_initial"
branch_labels = None
depends_on = None

exam_mode = postgresql.ENUM("ONLINE", "OFFLINE", name="exam_mode")
attempt_status = postgresql.ENUM(
    "IN_PROGRESS", "SUBMITTED", "AUTO_SUBMITTED", name="attempt_status"
)
proctor_event_type = postgresql.ENUM(
    "TAB_SWITCH", "FULLSCREEN_EXIT", "NO_FACE", "MULTI_FACE",
    name="proctor_event_type",
)
grade_column = postgresql.ENUM(
    "Nursery", "LKG", "UKG", "1", "2", "3", "4", "5", "6", "7", "8",
    "9", "10", "11", "12", name="grade", create_type=False,
)
exam_mode_column = postgresql.ENUM(
    "ONLINE", "OFFLINE", name="exam_mode", create_type=False
)
attempt_status_column = postgresql.ENUM(
    "IN_PROGRESS", "SUBMITTED", "AUTO_SUBMITTED",
    name="attempt_status", create_type=False,
)
proctor_event_type_column = postgresql.ENUM(
    "TAB_SWITCH", "FULLSCREEN_EXIT", "NO_FACE", "MULTI_FACE",
    name="proctor_event_type", create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    exam_mode.create(bind, checkfirst=True)
    attempt_status.create(bind, checkfirst=True)
    proctor_event_type.create(bind, checkfirst=True)

    op.create_table(
        "exams",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("subject", sa.String(100), nullable=False),
        sa.Column("grade", grade_column, nullable=False),
        sa.Column("mode", exam_mode_column, nullable=False),
        sa.Column("duration_mins", sa.Integer(), nullable=False),
        sa.Column("total_marks", sa.Float(), nullable=False),
        sa.Column("negative_marking", sa.Float(), server_default="0", nullable=False),
        sa.Column("proctoring_enabled", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("is_published", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_table(
        "questions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("exam_id", sa.Integer(), sa.ForeignKey("exams.id", ondelete="CASCADE"), nullable=False),
        sa.Column("section", sa.String(100), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("options", postgresql.JSONB(), nullable=False),
        sa.Column("correct_index", sa.Integer(), nullable=False),
        sa.Column("marks", sa.Float(), nullable=False),
        sa.CheckConstraint("correct_index >= 0 AND correct_index <= 3", name="ck_questions_correct_index"),
    )
    op.create_table(
        "exam_attempts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("exam_id", sa.Integer(), sa.ForeignKey("exams.id"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("status", attempt_status_column, nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("server_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("score", sa.Float(), server_default="0", nullable=False),
        sa.Column("wrong_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("strike_count", sa.Integer(), server_default="0", nullable=False),
    )
    op.create_index("ix_exam_attempts_exam_id", "exam_attempts", ["exam_id"])
    op.create_index("ix_exam_attempts_user_id", "exam_attempts", ["user_id"])
    op.create_table(
        "attempt_answers",
        sa.Column("attempt_id", sa.Integer(), sa.ForeignKey("exam_attempts.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("question_id", sa.Integer(), sa.ForeignKey("questions.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("selected_index", sa.Integer(), nullable=True),
        sa.Column("marked_for_review", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.create_table(
        "proctoring_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("attempt_id", sa.Integer(), sa.ForeignKey("exam_attempts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", proctor_event_type_column, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_proctoring_events_attempt_id", "proctoring_events", ["attempt_id"])


def downgrade() -> None:
    op.drop_index("ix_proctoring_events_attempt_id", table_name="proctoring_events")
    op.drop_table("proctoring_events")
    op.drop_table("attempt_answers")
    op.drop_index("ix_exam_attempts_user_id", table_name="exam_attempts")
    op.drop_index("ix_exam_attempts_exam_id", table_name="exam_attempts")
    op.drop_table("exam_attempts")
    op.drop_table("questions")
    op.drop_table("exams")
    proctor_event_type.drop(op.get_bind(), checkfirst=True)
    attempt_status.drop(op.get_bind(), checkfirst=True)
    exam_mode.drop(op.get_bind(), checkfirst=True)
