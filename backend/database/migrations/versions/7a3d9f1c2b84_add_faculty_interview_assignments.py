"""add faculty roles and interview assignments

Revision ID: 7a3d9f1c2b84
Revises: 5dceec1e582e
Create Date: 2026-11-04 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "7a3d9f1c2b84"
down_revision: Union[str, Sequence[str], None] = "5dceec1e582e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "is_faculty",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
    )
    op.add_column(
        "interviews",
        sa.Column(
            "faculty_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
    )
    op.create_foreign_key(
        "fk_interviews_faculty_user_id_users",
        "interviews",
        "users",
        ["faculty_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_interviews_faculty_user_id",
        "interviews",
        ["faculty_user_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_interviews_faculty_user_id", table_name="interviews")
    op.drop_constraint(
        "fk_interviews_faculty_user_id_users",
        "interviews",
        type_="foreignkey",
    )
    op.drop_column("interviews", "faculty_user_id")
    op.drop_column("users", "is_faculty")
