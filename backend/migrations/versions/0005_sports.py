"""Offline sports events, athlete passes and trial evaluations."""
import sqlalchemy as sa
from alembic import op

revision = "0005_sports"
down_revision = "0004_academics"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sports_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("sport", sa.String(50), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("event_date", sa.Date(), nullable=False),
        sa.Column("venue", sa.String(200), nullable=False),
        sa.Column("categories", sa.JSON(), nullable=False),
        sa.Column("age_groups", sa.JSON(), nullable=False),
        sa.Column("accepting", sa.Boolean(), nullable=False),
        sa.Column("demo", sa.Boolean(), nullable=False),
    )
    op.create_table(
        "sports_registrations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("event_id", sa.Integer(), sa.ForeignKey("sports_events.id"), nullable=False),
        sa.Column("athlete_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("registered_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("category", sa.String(50), nullable=False),
        sa.Column("age_group", sa.String(50), nullable=False),
        sa.Column("coach_consent", sa.Boolean(), nullable=False),
        sa.Column("code", sa.String(24), unique=True, nullable=False),
        sa.Column("checked_in", sa.Boolean(), nullable=False),
        sa.Column("score", sa.String(50)),
        sa.Column("medal", sa.String(10)),
        sa.Column("talent", sa.String(50)),
        sa.Column("coach_id", sa.Integer(), sa.ForeignKey("users.id")),
        sa.UniqueConstraint("event_id", "athlete_id"),
    )


def downgrade() -> None:
    op.drop_table("sports_registrations")
    op.drop_table("sports_events")
