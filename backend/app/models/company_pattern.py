import uuid

from sqlalchemy import Column, DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID

from app.core.database import Base


class CompanyPattern(Base):
    __tablename__ = "company_patterns"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    company_name = Column(String(120), nullable=False)
    role_family = Column(String(120), nullable=False)
    official_source_url = Column(Text, nullable=False)
    published_sections = Column(JSON, nullable=True)
    draft_sections = Column(JSON, nullable=False)
    version = Column(Integer, nullable=False, default=0, server_default="0")
    status = Column(String(24), nullable=False, default="DRAFT", server_default="DRAFT")
    source_fingerprint = Column(String(64), nullable=True)
    pending_source_fingerprint = Column(String(64), nullable=True)
    checked_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())


class CompanyPatternVersion(Base):
    __tablename__ = "company_pattern_versions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    company_pattern_id = Column(
        UUID(as_uuid=True),
        ForeignKey("company_patterns.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version = Column(Integer, nullable=False)
    sections = Column(JSON, nullable=False)
    source_fingerprint = Column(String(64), nullable=True)
    reviewed_by_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    published_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        UniqueConstraint("company_pattern_id", "version", name="uq_company_pattern_version"),
    )
