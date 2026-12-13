"""merge coding mode and answer rubric migration heads

Revision ID: a8c391d4f672
Revises: b7d4e2a1c903, e5c1b72d9a46
Create Date: 2026-12-13 00:00:00.000000
"""
from typing import Sequence, Union

revision: str = "a8c391d4f672"
down_revision: Union[str, Sequence[str], None] = ("b7d4e2a1c903", "e5c1b72d9a46")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
