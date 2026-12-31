"""Extend class coverage and record guardian consent without retaining birth dates."""
from alembic import op
import sqlalchemy as sa

revision = "0003_consent"
down_revision = "0002_exams"


def upgrade():
    op.execute("ALTER TYPE grade ADD VALUE IF NOT EXISTS 'Undergraduate'")
    op.execute("ALTER TYPE grade ADD VALUE IF NOT EXISTS 'After MBBS'")
    op.add_column("student_profiles", sa.Column("guardian_consent_at", sa.DateTime(timezone=True)))
    op.add_column("student_profiles", sa.Column("guardian_email", sa.String(320)))
    op.execute("""
        INSERT INTO student_profiles (user_id, grade, interest_category)
        SELECT user_id, grade, sport_category FROM sports_leads WHERE user_id IS NOT NULL
        ON CONFLICT (user_id) DO NOTHING
    """)


def downgrade():
    # Keep enum values and existing profiles to avoid losing enrolled students.
    op.drop_column("student_profiles", "guardian_email")
    op.drop_column("student_profiles", "guardian_consent_at")
