"""snapshot company pattern on interviews

Revision ID: f2a8d14c6b30
Revises: e3b91a7c2f46
Create Date: 2027-01-02 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "f2a8d14c6b30"
down_revision: Union[str, Sequence[str], None] = "e3b91a7c2f46"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("interviews", sa.Column("company_pattern_version", sa.Integer(), nullable=True))
    op.add_column("interviews", sa.Column("company_pattern_sections", sa.JSON(), nullable=True))
    op.add_column("interviews", sa.Column("company_pattern_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_index("ix_interviews_company_pattern_id", "interviews", ["company_pattern_id"])
    op.create_foreign_key(
        "fk_interviews_company_pattern_id_company_patterns",
        "interviews",
        "company_patterns",
        ["company_pattern_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_interviews_company_pattern_id_company_patterns", "interviews", type_="foreignkey")
    op.drop_index("ix_interviews_company_pattern_id", table_name="interviews")
    op.drop_column("interviews", "company_pattern_id")
    op.drop_column("interviews", "company_pattern_sections")
    op.drop_column("interviews", "company_pattern_version")
