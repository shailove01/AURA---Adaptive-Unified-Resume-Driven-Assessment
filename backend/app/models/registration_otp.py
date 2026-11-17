import uuid

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID

from app.core.database import Base


class RegistrationOtp(Base):
    """Short-lived candidate signup data, retained only until email verification."""

    __tablename__ = "registration_otp_challenges"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), nullable=False, unique=True)
    full_name = Column(String(120), nullable=False)
    password_hash = Column(String(255), nullable=False)
    college_id = Column(
        UUID(as_uuid=True),
        ForeignKey("colleges.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    section_id = Column(
        UUID(as_uuid=True),
        ForeignKey("college_sections.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    otp_digest = Column(String(64), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    sent_at = Column(DateTime(timezone=True), nullable=False)
    send_window_started_at = Column(DateTime(timezone=True), nullable=False)
    send_count = Column(Integer, nullable=False, default=1, server_default="1")
    failed_attempts = Column(Integer, nullable=False, default=0, server_default="0")
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
