import uuid

from sqlalchemy import Boolean, Column, DateTime, Integer, String, ForeignKey, JSON, func
from sqlalchemy.dialects.postgresql import UUID

from app.core.database import Base
from app.interview.enums import InterviewStage, InterviewStatus


class Interview(Base):
    __tablename__ = "interviews"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    college_id = Column(
        UUID(as_uuid=True),
        ForeignKey(
            "colleges.id",
            ondelete="RESTRICT",
            name="fk_interviews_college_id_colleges",
        ),
        nullable=False,
        index=True,
    )
    user_id = Column(UUID(as_uuid=True),
                     ForeignKey("users.id", ondelete = "SET NULL"),
                     nullable = True,
                     index = True)
    faculty_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey(
            "users.id",
            ondelete="SET NULL",
            name="fk_interviews_faculty_user_id_users",
        ),
        nullable=True,
        index=True,
    )
    company_pattern_id = Column(
        UUID(as_uuid=True),
        ForeignKey("company_patterns.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    company_pattern_version = Column(Integer, nullable=True)
    company_pattern_sections = Column(JSON, nullable=True)
    role = Column(String(100), nullable=False)
    difficulty = Column(String(30), nullable=False, default="CREATED")
    status = Column(
        String(30),
        nullable=False,
        default=InterviewStatus.CREATED.value,
    )
    coding_required = Column(Boolean, nullable=False, default=False)
    interview_mode = Column(
        String(20), nullable=False, default="STANDARD", server_default="STANDARD"
    )
    section_type = Column(
        String(24), nullable=False, default="TECHNICAL", server_default="TECHNICAL"
    )
    time_limit_seconds = Column(Integer, nullable=True)
    deadline_at = Column(DateTime(timezone=True), nullable=True)
    current_stage = Column(
        String(30),
        nullable=False,
        default=InterviewStage.SETUP.value,
    )
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
