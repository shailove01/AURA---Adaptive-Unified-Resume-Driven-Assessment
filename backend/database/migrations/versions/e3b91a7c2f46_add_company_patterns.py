"""add versioned company practice patterns

Revision ID: e3b91a7c2f46
Revises: d7a21f3c904b
Create Date: 2027-01-01 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "e3b91a7c2f46"
down_revision: Union[str, Sequence[str], None] = "d7a21f3c904b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "company_patterns",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("company_name", sa.String(length=120), nullable=False),
        sa.Column("role_family", sa.String(length=120), nullable=False),
        sa.Column("official_source_url", sa.Text(), nullable=False),
        sa.Column("published_sections", sa.JSON(), nullable=True),
        sa.Column("draft_sections", sa.JSON(), nullable=False),
        sa.Column("version", sa.Integer(), server_default="0", nullable=False),
        sa.Column("status", sa.String(length=24), server_default="DRAFT", nullable=False),
        sa.Column("source_fingerprint", sa.String(length=64), nullable=True),
        sa.Column("pending_source_fingerprint", sa.String(length=64), nullable=True),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_table(
        "company_pattern_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("company_pattern_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("sections", sa.JSON(), nullable=False),
        sa.Column("source_fingerprint", sa.String(length=64), nullable=True),
        sa.Column("reviewed_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["company_pattern_id"], ["company_patterns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("company_pattern_id", "version", name="uq_company_pattern_version"),
    )
    op.create_index("ix_company_pattern_versions_company_pattern_id", "company_pattern_versions", ["company_pattern_id"])


def downgrade() -> None:
    op.drop_index("ix_company_pattern_versions_company_pattern_id", table_name="company_pattern_versions")
    op.drop_table("company_pattern_versions")
    op.drop_table("company_patterns")
