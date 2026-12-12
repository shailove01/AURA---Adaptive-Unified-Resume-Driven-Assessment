from fastapi import APIRouter, Depends, HTTPException, Request, status
from starlette.concurrency import run_in_threadpool

from app.auth.dependencies import get_current_user
from app.core.rate_limit import limiter
from app.models.user import User
from app.resume.insights import (
    ResumeInsightsError,
    ResumeInsightsUnavailable,
    analyze_resume,
    answer_resume_question,
)
from app.schemas.resume_insights import (
    ResumeChatInput,
    ResumeChatResponse,
    ResumeInsightsInput,
    ResumeInsightsResponse,
)


router = APIRouter(prefix="/resume-insights", tags=["Resume insights"])
GUIDANCE_NOTE = (
    "AI suggestions are based only on the text you supplied. They do not "
    "confirm formal eligibility or make a hiring decision; verify requirements "
    "with the employer."
)


def require_candidate(current_user: User = Depends(get_current_user)) -> User:
    if current_user.is_admin or current_user.is_faculty or current_user.is_platform_owner:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Candidate access required",
        )
    return current_user


@router.post("/analyze", response_model=ResumeInsightsResponse)
# The authenticated-user key keeps each student's allowance independent.
# Twenty analyses per hour supports normal iteration while bounding AI spend.
@limiter.limit("20/hour")
async def analyze_resume_endpoint(
    request: Request,
    payload: ResumeInsightsInput,
    _current_user: User = Depends(require_candidate),
):
    try:
        result = await run_in_threadpool(analyze_resume, payload)
    except ResumeInsightsUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except ResumeInsightsError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
    return result.model_dump() | {"guidance_note": GUIDANCE_NOTE}


@router.post("/chat", response_model=ResumeChatResponse)
@limiter.limit("20/hour")
async def ask_resume_question_endpoint(
    request: Request,
    payload: ResumeChatInput,
    _current_user: User = Depends(require_candidate),
):
    try:
        return await run_in_threadpool(answer_resume_question, payload)
    except ResumeInsightsUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except ResumeInsightsError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
