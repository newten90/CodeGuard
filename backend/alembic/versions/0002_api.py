"""Versi sesi pengguna dan waktu pengiriman pekerjaan."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "users",
        sa.Column("token_version", sa.Integer, nullable=False, server_default="1"),
    )
    op.add_column(
        "similarity_runs", sa.Column("dispatched_at", sa.DateTime(timezone=True))
    )


def downgrade():
    op.drop_column("similarity_runs", "dispatched_at")
    op.drop_column("users", "token_version")
