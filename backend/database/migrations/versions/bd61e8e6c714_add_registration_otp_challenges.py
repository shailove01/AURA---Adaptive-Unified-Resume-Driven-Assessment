"""add short-lived email verification challenges for candidate signup

Revision ID: bd61e8e6c714
Revises: a92b17c6d3e4
Create Date: 2026-11-16 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "bd61e8e6c714"
down_revision: Union[str, Sequence[str], None] = "a92b17c6d3e4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "registration_otp_challenges",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("college_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("section_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("otp_digest", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("send_window_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("send_count", sa.Integer(), server_default="1", nullable=False),
        sa.Column("failed_attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["college_id"], ["colleges.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["section_id"], ["college_sections.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index(
        "ix_registration_otp_challenges_expires_at",
        "registration_otp_challenges",
        ["expires_at"],
    )
    op.create_index(
        "ix_registration_otp_challenges_college_id",
        "registration_otp_challenges",
        ["college_id"],
    )
    op.create_index(
        "ix_registration_otp_challenges_section_id",
        "registration_otp_challenges",
        ["section_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_registration_otp_challenges_section_id", table_name="registration_otp_challenges")
    op.drop_index("ix_registration_otp_challenges_college_id", table_name="registration_otp_challenges")
    op.drop_index("ix_registration_otp_challenges_expires_at", table_name="registration_otp_challenges")
    op.drop_table("registration_otp_challenges")
