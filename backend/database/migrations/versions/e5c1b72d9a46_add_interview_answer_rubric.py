"""Add answer rubric scores to interview turns.

Revision ID: e5c1b72d9a46
Revises: c4f7a18d29e0
"""
from alembic import op
import sqlalchemy as sa


revision = "e5c1b72d9a46"
down_revision = "c4f7a18d29e0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("interview_turns", sa.Column("relevance_score", sa.Integer(), nullable=True))
    op.add_column("interview_turns", sa.Column("evidence_score", sa.Integer(), nullable=True))
    op.add_column("interview_turns", sa.Column("completeness_score", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("interview_turns", "completeness_score")
    op.drop_column("interview_turns", "evidence_score")
    op.drop_column("interview_turns", "relevance_score")
