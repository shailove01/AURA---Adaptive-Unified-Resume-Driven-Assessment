"""add current stage to interviews

Revision ID: 0076a6d894d0
Revises: c8a2a52725aa
Create Date: 2026-09-10 01:32:45.492264

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0076a6d894d0'
down_revision: Union[str, Sequence[str], None] = 'c8a2a52725aa'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "interviews",
        sa.Column(
            "current_stage",
            sa.String(length=30),
            nullable=True,
        ),
    )

    op.execute(
        "UPDATE interviews "
        "SET current_stage = 'SETUP' "
        "WHERE current_stage IS NULL"
    )

    op.alter_column(
        "interviews",
        "current_stage",
        nullable=False,
    )

def downgrade() -> None:
    op.drop_column("interviews", "current_stage")
