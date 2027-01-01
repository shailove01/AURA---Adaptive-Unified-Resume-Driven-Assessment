"""add practice section type to interviews

Revision ID: d7a21f3c904b
Revises: a8c391d4f672, c4f7a18d29e0
Create Date: 2026-12-29 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d7a21f3c904b"
down_revision: Union[str, Sequence[str], None] = (
    "a8c391d4f672",
    "c4f7a18d29e0",
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "interviews",
        sa.Column(
            "section_type",
            sa.String(length=24),
            nullable=False,
            server_default="TECHNICAL",
        ),
    )
    op.add_column(
        "interviews",
        sa.Column("time_limit_seconds", sa.Integer(), nullable=True),
    )
    op.add_column(
        "interviews",
        sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "interview_turns",
        sa.Column("answer_options", sa.JSON(), nullable=True),
    )
    op.add_column(
        "interview_turns",
        sa.Column("correct_answer", sa.String(length=500), nullable=True),
    )
    op.add_column(
        "interview_turns",
        sa.Column("answer_explanation", sa.Text(), nullable=True),
    )
    op.execute(
        "UPDATE interviews SET section_type = 'DSA' "
        "WHERE interview_mode = 'CODING' OR coding_required = TRUE"
    )


def downgrade() -> None:
    op.drop_column("interview_turns", "answer_explanation")
    op.drop_column("interview_turns", "correct_answer")
    op.drop_column("interview_turns", "answer_options")
    op.drop_column("interviews", "deadline_at")
    op.drop_column("interviews", "time_limit_seconds")
    op.drop_column("interviews", "section_type")
