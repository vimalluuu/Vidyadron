"""Editable public announcement and banner."""
import sqlalchemy as sa
from alembic import op

revision = "0007_home"
down_revision = "0006_commerce"


def upgrade():
    op.create_table("home_content", sa.Column("id", sa.Integer, primary_key=True),
                    sa.Column("content", sa.JSON, nullable=False))


def downgrade():
    op.drop_table("home_content")
