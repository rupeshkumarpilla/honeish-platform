"""payment.status fits "partially_refunded"

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("payment", "status", type_=sa.String(24), existing_type=sa.String(16))


def downgrade() -> None:
    op.alter_column("payment", "status", type_=sa.String(16), existing_type=sa.String(24))
