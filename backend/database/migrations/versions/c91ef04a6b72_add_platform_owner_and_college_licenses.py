"""add platform owner and college licenses

Revision ID: c91ef04a6b72
Revises: b4a91d2e7c60
Create Date: 2026-11-12 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "c91ef04a6b72"
down_revision: Union[str, Sequence[str], None] = "b4a91d2e7c60"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "is_platform_owner",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
    )
    op.add_column(
        "colleges",
        sa.Column("admin_email", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "colleges",
        sa.Column(
            "is_legacy",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
    )
    op.add_column(
        "colleges",
        sa.Column(
            "is_suspended",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
    )
    op.execute(
        sa.text("UPDATE colleges SET is_legacy = true WHERE slug = 'aura-workspace'")
    )
    op.create_table(
        "college_licenses",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("college_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("key_hash", sa.String(length=64), nullable=False),
        sa.Column("key_prefix", sa.String(length=12), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "activated_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["college_id"], ["colleges.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["activated_by_user_id"],
            ["users.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_college_licenses_college_id",
        "college_licenses",
        ["college_id"],
    )
    op.create_index(
        "ix_college_licenses_key_hash",
        "college_licenses",
        ["key_hash"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_college_licenses_key_hash", table_name="college_licenses")
    op.drop_index("ix_college_licenses_college_id", table_name="college_licenses")
    op.drop_table("college_licenses")
    op.drop_column("colleges", "is_suspended")
    op.drop_column("colleges", "is_legacy")
    op.drop_column("colleges", "admin_email")
    op.drop_column("users", "is_platform_owner")
