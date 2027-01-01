from datetime import datetime
from typing import Literal
from pydantic import AnyHttpUrl, BaseModel, Field

from app.interview.enums import PracticeSectionType


class CompanyPatternSection(BaseModel):
    section_type: PracticeSectionType
    time_limit_seconds: int = Field(ge=60, le=14_400)
    question_count: int = Field(ge=1, le=100)


class CompanyPatternCreate(BaseModel):
    company_name: str = Field(min_length=2, max_length=120)
    role_family: str = Field(min_length=2, max_length=120)
    official_source_url: AnyHttpUrl
    sections: list[CompanyPatternSection] = Field(min_length=1, max_length=8)


class CompanyPatternUpdate(BaseModel):
    company_name: str | None = Field(default=None, min_length=2, max_length=120)
    role_family: str | None = Field(default=None, min_length=2, max_length=120)
    official_source_url: AnyHttpUrl | None = None
    sections: list[CompanyPatternSection] | None = Field(default=None, min_length=1, max_length=8)


class CompanyPatternResponse(BaseModel):
    id: str
    company_name: str
    role_family: str
    official_source_url: str
    sections: list[CompanyPatternSection]
    version: int
    status: Literal["DRAFT", "PUBLISHED", "REVIEW_REQUIRED"]
    checked_at: datetime | None
    source_changed: bool


class CompanyPatternVersionResponse(BaseModel):
    version: int
    sections: list[CompanyPatternSection]
    source_fingerprint: str | None
    published_at: datetime
