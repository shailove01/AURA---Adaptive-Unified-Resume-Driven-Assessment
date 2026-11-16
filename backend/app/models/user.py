import uuid

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID

from app.core.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    college_id = Column(
        UUID(as_uuid=True),
        ForeignKey(
            "colleges.id",
            ondelete="RESTRICT",
            name="fk_users_college_id_colleges",
        ),
        nullable=False,
        index=True,
    )

    section_id = Column(
        UUID(as_uuid=True),
        ForeignKey("college_sections.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    email = Column(
        String(255),
        unique=True,
        nullable=False,
        index=True,
    )

    password_hash = Column(
        String(255),
        nullable=False,
    )

    full_name = Column(
        String(120),
        nullable=False,
    )

    is_admin = Column(
        Boolean,
        nullable=False,
        default=False,
    )

    is_faculty = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )

    is_platform_owner = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )

    owner_recovery_key_hash = Column(String(255), nullable=True)
    owner_recovery_failed_attempts = Column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    owner_recovery_locked_until = Column(DateTime(timezone=True), nullable=True)

    is_active = Column(
        Boolean,
        nullable=False,
        default=True,
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
