from uuid import UUID
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class AdminDashboardResponse(BaseModel):
    total_users: int
    active_users: int
    total_interviews: int
    active_interviews: int
    completed_interviews: int
    total_answered_turns: int
    average_score: float | None


class FacultyInvitationCreate(BaseModel):
    full_name: str = Field(min_length=3, max_length=120)
    email: EmailStr


class FacultyInvitationCreated(BaseModel):
    id: str
    full_name: str
    email: EmailStr
    expires_at: datetime
    invitation_code: str


class FacultyInvitationListItem(BaseModel):
    id: str
    full_name: str
    email: EmailStr
    status: str
    expires_at: datetime
    created_at: datetime


class InterviewFacultyAssignmentUpdate(BaseModel):
    faculty_user_id: UUID | None


class InterviewFacultyAssignmentResponse(BaseModel):
    interview_id: str
    faculty_user_id: str | None


class FacultyListItem(BaseModel):
    id: str
    full_name: str
    email: str


class AdminUserListItem(FacultyListItem):
    is_admin: bool
    is_faculty: bool
    is_active: bool
    section_id: str | None = None


class AdminUserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    email: EmailStr | None = None


class AdminUserActiveUpdate(BaseModel):
    is_active: bool


class AdminCandidateListItem(FacultyListItem):
    total_interviews: int
    completed_interviews: int
    average_score: float | None


class AdminCandidateListResponse(BaseModel):
    candidates: list[AdminCandidateListItem]
    total: int
    limit: int
    offset: int


class CandidateInterviewPerformance(BaseModel):
    id: str
    candidate_name: str
    role: str
    status: str
    current_stage: str
    faculty_user_id: str | None
    total_turns: int
    evaluated_turns: int
    average_score: float | None
    last_evaluated_at: datetime | None


class CandidateStagePerformance(BaseModel):
    stage: str
    average_score: float
    evaluated_turns: int


class AdminCandidatePerformanceResponse(BaseModel):
    candidate: FacultyListItem
    total_interviews: int
    completed_interviews: int
    evaluated_answers: int
    average_score: float | None
    growth_points: float | None
    interviews: list[CandidateInterviewPerformance]
    stage_performance: list[CandidateStagePerformance]


class ReportInterviewListItem(BaseModel):
    id: str
    candidate_name: str
    role: str
    status: str
    current_stage: str
    faculty_user_id: str | None = None
