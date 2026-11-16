"""add college tenant boundaries

Revision ID: b4a91d2e7c60
Revises: 7a3d9f1c2b84
Create Date: 2026-11-12 00:00:00.000000

"""
from typing import Sequence, Union
import uuid

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "b4a91d2e7c60"
down_revision: Union[str, Sequence[str], None] = "7a3d9f1c2b84"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "colleges",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("slug", sa.String(length=100), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_colleges_slug", "colleges", ["slug"], unique=True)

    op.add_column(
        "users",
        sa.Column("college_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "interviews",
        sa.Column("college_id", postgresql.UUID(as_uuid=True), nullable=True),
    )

    legacy_college_id = uuid.uuid4()
    connection = op.get_bind()
    college_id_parameter = sa.bindparam(
        "college_id",
        type_=postgresql.UUID(as_uuid=True),
    )
    connection.execute(
        sa.text(
            "INSERT INTO colleges (id, name, slug) "
            "VALUES (:id, :name, :slug)"
        ).bindparams(sa.bindparam("id", type_=postgresql.UUID(as_uuid=True))),
        {
            "id": legacy_college_id,
            "name": "AURA Workspace",
            "slug": "aura-workspace",
        },
    )
    connection.execute(
        sa.text("UPDATE users SET college_id = :college_id").bindparams(
            college_id_parameter
        ),
        {"college_id": legacy_college_id},
    )
    connection.execute(
        sa.text("UPDATE interviews SET college_id = :college_id").bindparams(
            college_id_parameter
        ),
        {"college_id": legacy_college_id},
    )

    op.alter_column("users", "college_id", nullable=False)
    op.alter_column("interviews", "college_id", nullable=False)
    op.create_foreign_key(
        "fk_users_college_id_colleges",
        "users",
        "colleges",
        ["college_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_interviews_college_id_colleges",
        "interviews",
        "colleges",
        ["college_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index("ix_users_college_id", "users", ["college_id"])
    op.create_index("ix_interviews_college_id", "interviews", ["college_id"])


def downgrade() -> None:
    op.drop_index("ix_interviews_college_id", table_name="interviews")
    op.drop_index("ix_users_college_id", table_name="users")
    op.drop_constraint(
        "fk_interviews_college_id_colleges",
        "interviews",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_users_college_id_colleges",
        "users",
        type_="foreignkey",
    )
    op.drop_column("interviews", "college_id")
    op.drop_column("users", "college_id")
    op.drop_index("ix_colleges_slug", table_name="colleges")
    op.drop_table("colleges")
