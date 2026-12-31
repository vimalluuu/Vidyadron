"""Initial Vidyadron schema.

Revision ID: 0001_initial
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

user_role = postgresql.ENUM(
    "STUDENT", "SCHOOL_ADMIN", "COORDINATOR", "COACH_ACADEMY", "ADMIN",
    name="user_role",
)
organization_type = postgresql.ENUM("SCHOOL", "ACADEMY", name="organization_type")
grade = postgresql.ENUM(
    "Nursery", "LKG", "UKG", "1", "2", "3", "4", "5", "6", "7", "8",
    "9", "10", "11", "12", name="grade",
)
user_role_column = postgresql.ENUM(
    "STUDENT", "SCHOOL_ADMIN", "COORDINATOR", "COACH_ACADEMY", "ADMIN",
    name="user_role", create_type=False,
)
organization_type_column = postgresql.ENUM(
    "SCHOOL", "ACADEMY", name="organization_type", create_type=False
)
grade_column = postgresql.ENUM(
    "Nursery", "LKG", "UKG", "1", "2", "3", "4", "5", "6", "7", "8",
    "9", "10", "11", "12", name="grade", create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    user_role.create(bind, checkfirst=True)
    organization_type.create(bind, checkfirst=True)
    grade.create(bind, checkfirst=True)

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("mobile", sa.String(16), nullable=False),
        sa.Column("full_name", sa.String(160), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", user_role_column, nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("email"),
        sa.UniqueConstraint("mobile"),
    )
    op.create_table(
        "organizations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("org_type", organization_type_column, nullable=False),
        sa.Column("admin_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("contact_email", sa.String(320), nullable=False),
        sa.Column("contact_mobile", sa.String(16), nullable=False),
        sa.Column("grade_scope", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_table(
        "student_profiles",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("grade", grade_column, nullable=False),
        sa.Column("school_id", sa.Integer(), sa.ForeignKey("organizations.id"), nullable=True),
        sa.Column("interest_category", sa.String(100), nullable=False),
    )
    op.create_table(
        "sports_leads",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("full_name", sa.String(160), nullable=False),
        sa.Column("mobile", sa.String(16), nullable=False),
        sa.Column("grade", grade_column, nullable=False),
        sa.Column("sport_category", sa.String(100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("sports_leads")
    op.drop_table("student_profiles")
    op.drop_table("organizations")
    op.drop_table("users")
    grade.drop(op.get_bind(), checkfirst=True)
    organization_type.drop(op.get_bind(), checkfirst=True)
    user_role.drop(op.get_bind(), checkfirst=True)
