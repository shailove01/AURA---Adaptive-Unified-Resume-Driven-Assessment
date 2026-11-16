"""create faculty invitations

Revision ID: d180fca247b1
Revises: c91ef04a6b72
Create Date: 2026-11-12 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "d180fca247b1"
down_revision: Union[str, Sequence[str], None] = "c91ef04a6b72"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "faculty_invitations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("college_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("accepted_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["college_id"], ["colleges.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["accepted_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index(
        "ix_faculty_invitations_college_id",
        "faculty_invitations",
        ["college_id"],
    )
    op.create_index(
        "ix_faculty_invitations_token_hash",
        "faculty_invitations",
        ["token_hash"],
        unique=True,
    )
    op.create_index(
        "ix_faculty_invitations_college_email",
        "faculty_invitations",
        ["college_id", "email"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_faculty_invitations_college_email",
        table_name="faculty_invitations",
    )
    op.drop_index(
        "ix_faculty_invitations_token_hash",
        table_name="faculty_invitations",
    )
    op.drop_index(
        "ix_faculty_invitations_college_id",
        table_name="faculty_invitations",
    )
    op.drop_table("faculty_invitations")
