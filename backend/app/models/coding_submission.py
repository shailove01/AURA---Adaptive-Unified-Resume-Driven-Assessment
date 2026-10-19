import uuid

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from app.core.database import Base

class CodingSubmission(Base):
    __tablename__ = "coding_submissions"
    id = Column(UUID(as_uuid=True),
                primary_key=True,
                default=uuid.uuid4)

    interview_id = Column(UUID(as_uuid=True),
                          ForeignKey("interviews.id", ondelete="CASCADE"),
                           nullable=False,
                            index=True )
    turn_id = Column(UUID(as_uuid=True),
                     ForeignKey("interview_turns.id", ondelete="CASCADE"),
                     nullable=False,
                     index=True)
    language = Column(String(30),
                      nullable=False)

    source_code = Column(Text,
                         nullable = False)

    execution_status = Column(String(30),
                              nullable = False,
                              default="PENDING")
    judge0_token = Column(String(64),
                          nullable=True,
                          unique=True,
                          index=True)

    stdout = Column(Text, nullable=True)
    stderr = Column(Text, nullable=True)
    score = Column(Integer, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now())