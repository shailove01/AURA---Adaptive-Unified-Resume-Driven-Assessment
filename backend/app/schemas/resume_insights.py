from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ResumeInsightsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_text: str = Field(min_length=1, max_length=50_000)
    job_description: str | None = Field(default=None, max_length=25_000)

    @field_validator("resume_text", "job_description")
    @classmethod
    def trim_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        return trimmed or None

    @model_validator(mode="after")
    def require_nonblank_resume(self):
        if not self.resume_text:
            raise ValueError("Resume text cannot be blank.")
        return self


class ResumeChatTurn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=1_500)


class ResumeChatInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_text: str | None = Field(default=None, max_length=50_000)
    job_description: str | None = Field(default=None, max_length=25_000)
    question: str = Field(min_length=1, max_length=1_000)
    history: list[ResumeChatTurn] = Field(default_factory=list, max_length=8)
    interview_role: str | None = Field(default=None, max_length=120)
    interview_question: str | None = Field(default=None, max_length=10_000)
    candidate_answer: str | None = Field(default=None, max_length=20_000)
    interview_feedback: str | None = Field(default=None, max_length=5_000)

    @field_validator(
        "interview_role",
        "interview_question",
        "candidate_answer",
        "interview_feedback",
    )
    @classmethod
    def trim_interview_context(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        return trimmed or None

    @field_validator("question")
    @classmethod
    def trim_question(cls, value: str) -> str:
        return value.strip()

    @field_validator("resume_text", "job_description")
    @classmethod
    def trim_source_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        return trimmed or None

    @model_validator(mode="after")
    def validate_question_and_history(self):
        if not self.question:
            raise ValueError("Question cannot be blank.")
        if sum(len(turn.content) for turn in self.history) > 6_000:
            raise ValueError("Conversation history is too long.")
        if not any((
            self.resume_text,
            self.job_description,
            self.interview_question,
            self.candidate_answer,
            self.interview_feedback,
        )):
            raise ValueError("Provide a resume or an interview question for context.")
        return self


class EvidenceReference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: Literal[
        "resume",
        "job_description",
        "interview_question",
        "candidate_answer",
        "interview_feedback",
    ]
    quote: str = Field(min_length=1, max_length=400)


class ResumeInsightPoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=2, max_length=100)
    explanation: str = Field(min_length=5, max_length=500)
    evidence: list[EvidenceReference] = Field(min_length=1, max_length=3)


class JobRequirementToVerify(BaseModel):
    model_config = ConfigDict(extra="forbid")

    requirement: str = Field(min_length=1, max_length=300)
    job_evidence: EvidenceReference
    resume_evidence: list[EvidenceReference] = Field(default_factory=list, max_length=3)


class ResumeInsightsResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role_suggestions: list[ResumeInsightPoint] = Field(default_factory=list, max_length=5)
    strengths: list[ResumeInsightPoint] = Field(default_factory=list, max_length=6)
    improvement_areas: list[ResumeInsightPoint] = Field(default_factory=list, max_length=6)
    requirements_to_verify: list[JobRequirementToVerify] = Field(
        default_factory=list, max_length=8
    )


class ResumeInsightsResponse(ResumeInsightsResult):
    guidance_note: str


class ResumeChatResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer: str = Field(min_length=1, max_length=2_000)
    evidence: list[EvidenceReference] = Field(default_factory=list, max_length=5)
