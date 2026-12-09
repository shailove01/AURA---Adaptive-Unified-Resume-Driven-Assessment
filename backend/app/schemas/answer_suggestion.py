from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.resume_insights import EvidenceReference


class InterviewAnswerSuggestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    suggested_answer: str = Field(min_length=1, max_length=6_000)
    key_improvements: list[str] = Field(default_factory=list, max_length=4)
    evidence: list[EvidenceReference] = Field(min_length=1, max_length=3)

    @field_validator("suggested_answer")
    @classmethod
    def trim_suggested_answer(cls, value: str) -> str:
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("Suggested answer cannot be blank")
        return trimmed

    @field_validator("key_improvements")
    @classmethod
    def trim_improvements(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip() for value in values if value.strip()]
        if any(len(value) > 300 for value in cleaned):
            raise ValueError("An improvement note is too long")
        return cleaned

    @field_validator("evidence")
    @classmethod
    def require_answer_evidence(cls, values: list[EvidenceReference]) -> list[EvidenceReference]:
        if any(item.source != "candidate_answer" for item in values):
            raise ValueError("Answer evidence must come from the candidate answer")
        return values
