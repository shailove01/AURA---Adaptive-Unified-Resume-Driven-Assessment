from datetime import datetime
from typing import Literal
from pydantic import AnyHttpUrl, BaseModel, Field, model_validator

from app.interview.enums import PracticeSectionType


class CompanyPatternSection(BaseModel):
    section_type: PracticeSectionType
    time_limit_seconds: int = Field(ge=60, le=14_400)
    question_count: int = Field(ge=1, le=100)

    @model_validator(mode="after")
    def reject_combined_section(self):
        if self.section_type == PracticeSectionType.COMBINED:
            raise ValueError("A company pattern must list individual sections, not COMBINED")
        return self


def validate_section_plan(sections: list[CompanyPatternSection]):
    section_types = [section.section_type for section in sections]
    if len(set(section_types)) != len(section_types):
        raise ValueError("A company pattern can include each section only once")
    if sum(section.time_limit_seconds for section in sections) > 14_400:
        raise ValueError("A company pattern cannot exceed four hours")
    return sections


class CompanyPatternCreate(BaseModel):
    company_name: str = Field(min_length=2, max_length=120)
    role_family: str = Field(min_length=2, max_length=120)
    official_source_url: AnyHttpUrl
    sections: list[CompanyPatternSection] = Field(min_length=1, max_length=8)

    @model_validator(mode="after")
    def validate_plan(self):
        validate_section_plan(self.sections)
        return self


class CompanyPatternUpdate(BaseModel):
    company_name: str | None = Field(default=None, min_length=2, max_length=120)
    role_family: str | None = Field(default=None, min_length=2, max_length=120)
    official_source_url: AnyHttpUrl | None = None
    sections: list[CompanyPatternSection] | None = Field(default=None, min_length=1, max_length=8)

    @model_validator(mode="after")
    def validate_plan(self):
        if self.sections is not None:
            validate_section_plan(self.sections)
        return self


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
