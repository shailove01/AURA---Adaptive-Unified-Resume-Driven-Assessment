from enum import Enum
from pydantic import BaseModel , Field, field_validator
from app.interview.enums import InterviewStage, PracticeSectionType
from datetime import datetime
from typing import Optional
from uuid import UUID


class Difficulty (str , Enum):
    BEGINNER = "BEGINNER"
    INTERMEDIATE = "INTERMEDIATE"
    ADVANCED  = "ADVANCED"


class InterviewMode(str, Enum):
    STANDARD = "STANDARD"
    CODING = "CODING"


class InterviewCreate(BaseModel):
    role: str = Field(min_length=1, max_length=120)
    difficulty : Difficulty
    interview_mode: Optional[InterviewMode] = None
    section_type: Optional[PracticeSectionType] = None
    time_limit_seconds: int | None = Field(default=None, ge=60, le=14_400)
    company_pattern_id: UUID | None = None
    # None preserves the legacy role-based selection for older desktop clients.

    @field_validator("role")
    @classmethod
    def normalize_role(cls, value: str) -> str:
        normalized_value = value.strip()
        if not normalized_value:
            raise ValueError("role must not be blank")
        return normalized_value


class InterviewResponse(BaseModel):
    message : str
    id :str
    role : str
    difficulty : Difficulty
    status : str
    coding_required : bool
    interview_mode: InterviewMode = InterviewMode.STANDARD
    section_type: PracticeSectionType = PracticeSectionType.TECHNICAL
    time_limit_seconds: int | None = None
    deadline_at: datetime | None = None
    company_pattern_id: str | None = None
    company_pattern_version: int | None = None
    company_pattern_sections: list[dict] | None = None
    current_stage : InterviewStage
    created_at: datetime


class InterviewStageUpdate(BaseModel):
    next_stage : InterviewStage


class InterviewStageResponse(BaseModel):
    message : str
    id : str
    status :  str
    current_stage : InterviewStage
    deadline_at: datetime | None = None


class InterviewLifecycleResponse(BaseModel):
    message: str
    id: str
    status: str
    current_stage: InterviewStage
    deadline_at: datetime | None = None


class InterviewTurnCreate(BaseModel):
    question_text: str = Field(min_length=1,
                               max_length=10_000)
    @field_validator("question_text")
    @classmethod
    def normalize_question_text(cls, value: str) -> str:
        normalized_value = value.strip()

        if not normalized_value:
            raise ValueError("question_text must not be blank")
        return normalized_value


class InterviewTurnResponse(BaseModel):
    id : str
    interview_id : str
    stage : InterviewStage
    sequence_number : int
    question_text : str
    answer_options: list[str] | None = None
    candidate_answer : Optional[str]
    created_at : datetime
    score: int | None = None
    relevance_score: int | None = None
    evidence_score: int | None = None
    completeness_score: int | None = None
    feedback: str | None = None
    evaluated_at: datetime | None = None


class InterviewAnswerCreate(BaseModel):
    candidate_answer : str = Field(min_length=1,
                                   max_length=20_000)
    @field_validator("candidate_answer")
    @classmethod
    def normalize_candidate_answer(cls, value:str) -> str:
        normalized_value = value.strip()

        if not normalized_value:
            raise ValueError("candidate_answer must not be blank")
        return normalized_value


class InterviewTurnEvaluationCreate(BaseModel):
    score: int = Field(ge=0, le=10)
    feedback: str = Field(min_length=1, max_length=5_000)

    @field_validator("feedback")
    @classmethod
    def normalize_feedback(cls, value: str) -> str:
        normalized_value = value.strip()
        if not normalized_value:
            raise ValueError("feedback must not be blank")
        return normalized_value


class InterviewTurnEvaluationResponse(BaseModel):
    id : str
    interview_id : str
    score : int
    feedback : str
    evaluated_at : datetime


class InterviewTurnEvaluationStatusResponse(BaseModel):
    id: str
    interview_id: str
    message: str


class InterviewAIEvaluationResponse(BaseModel):
    id: str
    interview_id: str
    message: str
    score: int = Field(ge=0, le=10)
    relevance_score: int | None = Field(default=None, ge=0, le=10)
    evidence_score: int | None = Field(default=None, ge=0, le=10)
    completeness_score: int | None = Field(default=None, ge=0, le=10)
    feedback: str = Field(min_length=1, max_length=5_000)
    evaluated_at: datetime


class InterviewReportTurnResponse(BaseModel):
    id: str
    interview_id: str
    stage: InterviewStage
    sequence_number: int
    question_text: str
    candidate_answer: str | None
    score: int | None
    relevance_score: int | None = None
    evidence_score: int | None = None
    completeness_score: int | None = None
    feedback: str | None
    evaluated_at: datetime | None


class InterviewSummaryResponse(BaseModel):
    interview_id: str
    status: str
    current_stage: InterviewStage
    total_turns: int
    answered_turns: int
    evaluated_turns: int
    average_score: Optional[float]


class AdaptiveQuestionPlanResponse(BaseModel):
    interview_id: str
    current_stage: InterviewStage
    recommended_difficulty: Difficulty
    reason: str


class InterviewListItemResponse(BaseModel):
    id: str
    role : str
    difficulty : Difficulty
    status : str
    coding_required : bool
    interview_mode: InterviewMode = InterviewMode.STANDARD
    section_type: PracticeSectionType = PracticeSectionType.TECHNICAL
    time_limit_seconds: int | None = None
    deadline_at: datetime | None = None
    company_pattern_id: str | None = None
    company_pattern_version: int | None = None
    company_pattern_sections: list[dict] | None = None
    current_stage : InterviewStage
    created_at: datetime

class CandidateRubricAverages(BaseModel):
    evaluated_answers: int
    relevance_score: float | None
    evidence_score: float | None
    completeness_score: float | None


class CandidatePracticeProgress(BaseModel):
    interview_id: str
    role: str
    created_at: datetime
    evaluated_answers: int
    overall_score: float
    relevance_score: float
    evidence_score: float
    completeness_score: float


class CandidateDashboardResponse(BaseModel):
    total_interviews: int
    active_interviews: int
    completed_interviews: int
    total_answered_turns: int
    rubric_averages: CandidateRubricAverages
    recent_progress: list[CandidatePracticeProgress]
