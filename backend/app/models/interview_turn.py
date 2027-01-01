import uuid
from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from app.core.database import Base


class InterviewTurn(Base):
    __tablename__ = "interview_turns"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4)

    interview_id = Column(
        UUID(as_uuid=True),
        ForeignKey("interviews.id", ondelete="CASCADE"),
        nullable=False,
        index=True,)

    stage = Column(String(30), nullable=False)
    sequence_number = Column(Integer, nullable=False)

    question_text = Column(Text, nullable=False)
    answer_options = Column(JSON, nullable=True)
    correct_answer = Column(String(500), nullable=True)
    answer_explanation = Column(Text, nullable=True)
    candidate_answer = Column(Text, nullable=True)
    score = Column(Integer, nullable=True)
    relevance_score = Column(Integer, nullable=True)
    evidence_score = Column(Integer, nullable=True)
    completeness_score = Column(Integer, nullable=True)
    feedback = Column(Text, nullable=True)
    evaluated_at = Column(DateTime(timezone=True),
                          nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now())

    __table_args__ = (
        UniqueConstraint(
            "interview_id",
            "sequence_number",
            name="uq_interview_turn_sequence",
        ),
    )
