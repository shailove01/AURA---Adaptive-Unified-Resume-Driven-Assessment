"""add interview mode for coding practice

Revision ID: b7d4e2a1c903
Revises: f3c91b5a7e42
Create Date: 2026-12-13 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b7d4e2a1c903"
down_revision: Union[str, Sequence[str], None] = "f3c91b5a7e42"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "interviews",
        sa.Column(
            "interview_mode",
            sa.String(length=20),
            nullable=False,
            server_default="STANDARD",
        ),
    )


def downgrade() -> None:
    op.drop_column("interviews", "interview_mode")
