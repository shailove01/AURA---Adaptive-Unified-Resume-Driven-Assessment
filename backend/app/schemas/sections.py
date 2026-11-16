from uuid import UUID

from pydantic import BaseModel, Field


class CollegeSectionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    mentor_user_id: UUID | None = None


class CollegeSectionUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    mentor_user_id: UUID | None = None


class CollegeSectionResponse(BaseModel):
    id: str
    name: str
    mentor_user_id: str | None
    mentor_name: str | None
    student_count: int


class StudentSectionUpdate(BaseModel):
    section_id: UUID | None


class SectionStudentResponse(BaseModel):
    id: str
    full_name: str
    email: str
    is_active: bool
    total_interviews: int
    completed_interviews: int
    average_score: float | None
    growth_points: float | None
