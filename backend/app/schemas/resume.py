from pydantic import BaseModel, Field


class ResumeParseResponse(BaseModel):
    file_name: str
    extracted_text: str

class ResumeContextRequest(BaseModel):
    resume_text: str = Field(min_length=1, max_length=100_000)
