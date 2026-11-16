"""add college sections and student groups

Revision ID: f3c91b5a7e42
Revises: e4b1c6a9d302
Create Date: 2026-11-12 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "f3c91b5a7e42"
down_revision: Union[str, Sequence[str], None] = "e4b1c6a9d302"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "college_sections",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("college_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("mentor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["college_id"], ["colleges.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["mentor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("college_id", "name", name="uq_college_sections_college_name"),
    )
    op.create_index("ix_college_sections_college_id", "college_sections", ["college_id"])
    op.create_index("ix_college_sections_mentor_user_id", "college_sections", ["mentor_user_id"])
    op.add_column(
        "users",
        sa.Column("section_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_index("ix_users_section_id", "users", ["section_id"])
    op.create_foreign_key(
        "fk_users_section_id_college_sections",
        "users",
        "college_sections",
        ["section_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_users_section_id_college_sections", "users", type_="foreignkey")
    op.drop_index("ix_users_section_id", table_name="users")
    op.drop_column("users", "section_id")
    op.drop_index("ix_college_sections_mentor_user_id", table_name="college_sections")
    op.drop_index("ix_college_sections_college_id", table_name="college_sections")
    op.drop_table("college_sections")
