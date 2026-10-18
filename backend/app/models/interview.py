import uuid

from sqlalchemy import Boolean, Column, String, ForeignKey
from sqlalchemy.dialects.postgresql import UUID

from app.core.database import Base
from app.interview.enums import InterviewStage, InterviewStatus


class Interview(Base):
    __tablename__ = "interviews"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True),
                     ForeignKey("users.id", ondelete = "SET NULL"),
                     nullable = True,
                     index = True)
    role = Column(String(100), nullable=False)
    difficulty = Column(String(30), nullable=False, default="CREATED")
    status = Column(
        String(30),
        nullable=False,
        default=InterviewStatus.CREATED.value,
    )
    coding_required = Column(Boolean, nullable=False, default=False)
    current_stage = Column(
        String(30),
        nullable=False,
        default=InterviewStage.SETUP.value,
    )