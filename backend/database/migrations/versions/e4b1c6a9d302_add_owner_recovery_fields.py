"""add owner recovery code fields

Revision ID: e4b1c6a9d302
Revises: d180fca247b1
Create Date: 2026-11-12 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e4b1c6a9d302"
down_revision: Union[str, Sequence[str], None] = "d180fca247b1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("owner_recovery_key_hash", sa.String(length=255), nullable=True))
    op.add_column(
        "users",
        sa.Column(
            "owner_recovery_failed_attempts",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
    )
    op.add_column(
        "users",
        sa.Column("owner_recovery_locked_until", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("users", "owner_recovery_locked_until")
    op.drop_column("users", "owner_recovery_failed_attempts")
    op.drop_column("users", "owner_recovery_key_hash")
