from enum import Enum
from pydantic import BaseModel , Field
from app.interview.enums import InterviewStage
from datetime import datetime
from typing import Optional


class Difficulty (str , Enum):
    BEGINNER = "BEGINNER"
    INTERMEDIATE = "INTERMEDIATE"
    ADVANCED  = "ADVANCED"


class InterviewCreate(BaseModel):
    role : str
    difficulty : Difficulty


class InterviewResponse(BaseModel):
    message : str
    id :str
    role : str
    difficulty : Difficulty
    status : str
    coding_required : bool
    current_stage : InterviewStage


class InterviewStageUpdate(BaseModel):
    next_stage : InterviewStage


class InterviewStageResponse(BaseModel):
    message : str
    id : str
    status :  str
    current_stage : InterviewStage


class InterviewLifecycleResponse(BaseModel):
    message: str
    id: str
    status: str
    current_stage: InterviewStage


class InterviewTurnCreate(BaseModel):
    question_text: str


class InterviewTurnResponse(BaseModel):
    id : str
    interview_id : str
    stage : InterviewStage
    sequence_number : int
    question_text : str
    candidate_answer : Optional[str]
    created_at : datetime


class InterviewAnswerCreate(BaseModel):
    candidate_answer : str


class InterviewTurnEvaluationCreate(BaseModel):
    score: int = Field(ge=0, le=10)
    feedback:str


class InterviewTurnEvaluationResponse(BaseModel):
    id : str
    interview_id : str
    score : int
    feedback : str
    evaluated_at : datetime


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
    current_stage : InterviewStage

class CandidateDashboardResponse(BaseModel):
    total_interviews : int
    active_interviews : int
    completed_interviews : int
    total_answered_turns : int
    average_score : float | None