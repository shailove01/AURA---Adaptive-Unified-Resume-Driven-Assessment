from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from starlette.concurrency import run_in_threadpool

from app.auth.dependencies import get_current_user
from app.models.user import User
from app.core.rate_limit import limiter
from app.resume.parser import (
    MAX_RESUME_SIZE_BYTES,
    ResumeParseError,
    extract_resume_text,
)
from app.schemas.resume import ResumeParseResponse


router = APIRouter(prefix="/resume", tags=["Resume"])


@router.post("/parse", response_model=ResumeParseResponse)
@limiter.limit("10/hour")
async def parse_resume_endpoint(
    request: Request,
    file: UploadFile = File(...),
    _current_user: User = Depends(get_current_user),
):
    file_name = (
        (file.filename or "")
        .replace("\\", "/")
        .rsplit("/", maxsplit=1)[-1]
    )
    if not file_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="A resume file is required.",
        )

    extension = file_name.lower().rsplit(".", maxsplit=1)[-1]
    if extension not in {"pdf", "docx"}:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Choose a PDF or DOCX resume.",
        )

    try:
        content = await file.read(MAX_RESUME_SIZE_BYTES + 1)
    finally:
        await file.close()

    try:
        extracted_text = await run_in_threadpool(
            extract_resume_text,
            file_name,
            content,
        )
    except ResumeParseError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    return ResumeParseResponse(
        file_name=file_name,
        extracted_text=extracted_text,
    )
