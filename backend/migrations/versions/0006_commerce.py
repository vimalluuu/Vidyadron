"""Digital exam packs, sports fees and private study material."""
import sqlalchemy as sa
from alembic import op

revision = "0006_commerce"
down_revision = "0005_sports"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "digital_products",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("amount_paise", sa.Integer(), nullable=False),
        sa.Column("school_amount_paise", sa.Integer()),
        sa.Column("pdf_key", sa.String(255), unique=True),
        sa.Column("event_id", sa.Integer(), sa.ForeignKey("sports_events.id"), unique=True),
    )
    op.create_table(
        "product_exams",
        sa.Column("exam_id", sa.Integer(), sa.ForeignKey("exams.id"), primary_key=True),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("digital_products.id"), nullable=False),
    )
    op.create_table(
        "orders",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("digital_products.id"), nullable=False),
        sa.Column("mode", sa.String(4), nullable=False),
        sa.Column("school_license", sa.Boolean(), nullable=False),
        sa.Column("amount_paise", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("payment_id", sa.String(64), unique=True),
        sa.Column("paid_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("user_id", "product_id", "mode"),
    )


def downgrade() -> None:
    op.drop_table("orders")
    op.drop_table("product_exams")
    op.drop_table("digital_products")
