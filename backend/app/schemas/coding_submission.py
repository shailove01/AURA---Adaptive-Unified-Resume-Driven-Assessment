from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


SupportedLanguage = Literal[
    "python",
    "javascript",
    "java",
    "cpp"
]

class CodingSubmissionCreate(BaseModel):
    language: SupportedLanguage
    source_code: str = Field( min_length = 1,
                             max_length=50_000)


class CodingSubmissionResponse(BaseModel):
    id: str
    interview_id: str
    turn_id : str
    language : SupportedLanguage
    source_code: str
    execution_status : str
    stdout : str | None
    stderr : str | None
    score : int | None
    created_at : datetime