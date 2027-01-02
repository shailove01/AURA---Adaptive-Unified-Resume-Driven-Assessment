from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session
from sqlalchemy import or_
from starlette.concurrency import run_in_threadpool

from app.auth.dependencies import (
    get_accessible_interview,
    get_current_user,
    get_owned_interview,
    get_report_interview,
    require_staff,
)
from app.core.database import get_db
from app.core.rate_limit import limiter
from app.interview.answer_evaluator import GeminiEvaluationError
from app.interview.answer_suggester import (
    AnswerSuggestionError,
    AnswerSuggestionUnavailable,
    suggest_stronger_answer,
)
from app.interview.enums import InterviewStatus
from app.interview.question_generator import GeminiGenerationError
from app.interview.service import (
    advance_interview_stage,
    change_interview_status,
    complete_interview,
    create_interview as create_interview_service,
    create_interview_turn,
    evaluate_ai_interview_turn,
    evaluate_interview_turn,
    generate_ai_interview_turn,
    get_adaptive_question_plan,
    get_interview_summary,
    list_interview_turns,
    submit_interview_answer,
    user_interview_list,
    get_candidate_dashboard,
    create_coding_submission,
    get_coding_submission,
    execute_coding_submission,
    refresh_coding_submission_execution
)

from app.interview.state_machine import InvalidStageTransition
from app.models.interview import Interview
from app.models.interview_turn import InterviewTurn
from app.models.user import User
from app.models.college_section import CollegeSection
from app.schemas.coding_submission import CodingSubmissionCreate,CodingSubmissionResponse
from app.schemas.interview import (
    AdaptiveQuestionPlanResponse,
    InterviewAIEvaluationResponse,
    InterviewAnswerCreate,
    InterviewCreate,
    InterviewLifecycleResponse,
    InterviewResponse,
    InterviewStageResponse,
    InterviewStageUpdate,
    InterviewSummaryResponse,
    InterviewTurnCreate,
    InterviewTurnEvaluationCreate,
    InterviewTurnEvaluationResponse,
    InterviewReportTurnResponse,
    InterviewTurnResponse,
    InterviewListItemResponse,
    CandidateDashboardResponse
    )
from app.schemas.admin import ReportInterviewListItem
from app.schemas.answer_suggestion import InterviewAnswerSuggestion

from app.schemas.resume import ResumeContextRequest
from app.interview.judge0_client import (Judge0ConfigurationError,
                                         Judge0RequestError)


router = APIRouter()

@router.post("/interviews", response_model=InterviewResponse)
async def create_interview_endpoint(
    interview: InterviewCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    try:
        created_interview = create_interview_service(
            db=db,
            data=interview,
            user_id=current_user.id,
            college_id=current_user.college_id,
        )
    except InvalidStageTransition as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return {
        "message": "Interview Created Successfully",
        "id" : str(created_interview.id),
        "role": created_interview.role,
        "difficulty": created_interview.difficulty,
        "status" : created_interview.status,
        "coding_required" : created_interview.coding_required,
        "interview_mode": created_interview.interview_mode,
        "section_type": created_interview.section_type,
        "time_limit_seconds": created_interview.time_limit_seconds,
        "deadline_at": created_interview.deadline_at,
        "company_pattern_id": str(created_interview.company_pattern_id) if created_interview.company_pattern_id else None,
        "company_pattern_version": created_interview.company_pattern_version,
        "company_pattern_sections": created_interview.company_pattern_sections,
        "current_stage" : created_interview.current_stage,
        "created_at": created_interview.created_at,

    }
@router.get("/interviews",
            response_model=list[InterviewListItemResponse])
def list_my_interviews_endpoint(db : Session = Depends(get_db),
                                current_user: User= Depends(get_current_user)):
    interviews = user_interview_list(
        db=db,
        user_id=current_user.id)

    return[
        {
            "id":str(interview.id),
            "role": interview.role,
            "difficulty": interview.difficulty,
            "status" : interview.status,
            "coding_required": interview.coding_required,
            "interview_mode": interview.interview_mode,
            "section_type": interview.section_type,
            "time_limit_seconds": interview.time_limit_seconds,
            "deadline_at": interview.deadline_at,
            "company_pattern_id": str(interview.company_pattern_id) if interview.company_pattern_id else None,
            "company_pattern_version": interview.company_pattern_version,
            "company_pattern_sections": interview.company_pattern_sections,
            "current_stage": interview.current_stage,
            "created_at": interview.created_at,
        }
        for interview in interviews
    ]




@router.get("/dashboard",
            response_model = CandidateDashboardResponse)
def get_candidate_dashboard_endpoint(
    db: Session = Depends(get_db),
    current_user : User = Depends(get_current_user)):

    return get_candidate_dashboard(
        db=db,
        user_id=current_user.id)




@router.get(
    "/reports/interviews",
    response_model=list[ReportInterviewListItem],
)
def list_report_interviews_endpoint(
    db: Session = Depends(get_db),
    staff_user: User = Depends(require_staff),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    query = (
        db.query(Interview, User.full_name)
        .outerjoin(User, User.id == Interview.user_id)
        .filter(Interview.college_id == staff_user.college_id)
    )
    if not staff_user.is_admin:
        section_mentorship = db.query(CollegeSection.id).filter(
            CollegeSection.id == User.section_id,
            CollegeSection.college_id == staff_user.college_id,
            CollegeSection.mentor_user_id == staff_user.id,
        ).exists()
        query = query.filter(
            or_(Interview.faculty_user_id == staff_user.id, section_mentorship)
        )

    interviews = (
        query
        .order_by(Interview.id.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    return [
        {
            "id": str(interview.id),
            "candidate_name": candidate_name or "Candidate",
            "role": interview.role,
            "status": interview.status,
            "current_stage": interview.current_stage,
            "faculty_user_id": (
                str(interview.faculty_user_id)
                if interview.faculty_user_id is not None
                else None
            ),
        }
        for interview, candidate_name in interviews
    ]


@router.patch(
    "/interviews/{interview_id}/stage",
    response_model=InterviewStageResponse
)
def update_interview_stage(
    interview_id: UUID,
    payload: InterviewStageUpdate,
    db: Session = Depends(get_db),
    owned_interview: Interview = Depends(get_owned_interview)
):
    try:
        interview = advance_interview_stage(
            db=db,
            interview_id=interview_id,
            next_stage=payload.next_stage
        )
    except InvalidStageTransition as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc)
        )

    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found"
        )

    return {
        "message": "Interview stage updated successfully",
        "id": str(interview.id),
        "status": interview.status,
        "current_stage": interview.current_stage,
        "deadline_at": interview.deadline_at,
    }


@router.post(
    "/interviews/{interview_id}/complete",
    response_model=InterviewLifecycleResponse,
)
def complete_interview_endpoint(
    interview_id: UUID,
    db: Session = Depends(get_db),
    owned_interview: Interview = Depends(get_owned_interview),
):
    try:
        interview = complete_interview(db=db, interview_id=interview_id)
    except InvalidStageTransition as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found",
        )

    return {
        "message": "Interview completed successfully",
        "id": str(interview.id),
        "status": interview.status,
        "current_stage": interview.current_stage,
    }


@router.post(
    "/interviews/{interview_id}/pause",
    response_model=InterviewLifecycleResponse
)
def pause_interview(
    interview_id: UUID,
    db: Session = Depends(get_db),
    owned_interview: Interview = Depends(get_owned_interview)
):
    try:
        interview = change_interview_status(
            db=db,
            interview_id=interview_id,
            target_status=InterviewStatus.PAUSED
        )
    except InvalidStageTransition as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc)
        )

    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found"
        )

    return {
        "message": "Interview paused successfully",
        "id": str(interview.id),
        "status": interview.status,
        "current_stage": interview.current_stage,
        "deadline_at": interview.deadline_at,
    }

@router.post("/interviews/{interview_id}/resume",
             response_model = InterviewLifecycleResponse)
def resume_interview(interview_id: UUID,
                     db : Session = Depends(get_db),
                     owned_interview: Interview = Depends(get_owned_interview)):
    try:
        interview = change_interview_status(
            db=db,
            interview_id=interview_id,
            target_status=InterviewStatus.IN_PROGRESS
        )
    except InvalidStageTransition as exc:
        raise HTTPException(
            status_code = status.HTTP_409_NOT_FOUND,
            detail=str(exc)
        )
    if interview is None :
        raise HTTPException(
            status_code = status.HTTP_404_NOT_FOUND,
            detail = "Interview Not Found"
        )
    return{
        "message" : "Interview Resumed Successfully.",
        "id" : str(interview_id),
        "status" : interview.status,
        "current_stage" : interview.current_stage,
        "deadline_at": interview.deadline_at,
    }




@router.post(
    "/interviews/{interview_id}/cancel",
    response_model = InterviewLifecycleResponse
)
def cancel_interview(interview_id : UUID,
                     db: Session = Depends(get_db),
                     owned_interview: Interview = Depends(get_owned_interview)):
    try:
        interview = change_interview_status(
            db=db,
            interview_id=interview_id,
            target_status=InterviewStatus.CANCELLED
        )
    except InvalidStageTransition as exc:
        raise HTTPException(
            status_code = status.HTTP_409_CONFLICT,
            detail=str(exc)
        )
    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview Not Found"
        )
    return{
        "message": "Interview Cancelled Successfully",
        "id": str(interview_id),
        "status": interview.status,
        "current_stage": interview.current_stage,
        "deadline_at": interview.deadline_at,
    }
@router.post(
    "/interviews/{interview_id}/turns",
    response_model=InterviewTurnResponse
)
def create_interview_turn_endpoint(
    interview_id: UUID,
    payload: InterviewTurnCreate,
    db: Session = Depends(get_db),
    owned_interview: Interview = Depends(get_owned_interview)
):
    try:
        turn = create_interview_turn(
            db=db,
            interview_id=interview_id,
            data=payload
        )
    except InvalidStageTransition as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc)
        )

    if turn is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found"
        )

    return {
        "id": str(turn.id),
        "interview_id": str(turn.interview_id),
        "stage": turn.stage,
        "sequence_number": turn.sequence_number,
        "question_text": turn.question_text,
        "answer_options": turn.answer_options,
        "candidate_answer": turn.candidate_answer,
        "created_at": turn.created_at,
    }

@router.patch(
    "/interviews/{interview_id}/turns/{turn_id}/answer",
    response_model=InterviewTurnResponse,
)
def submit_interview_answer_endpoint(
    interview_id: UUID,
    turn_id: UUID,
    payload: InterviewAnswerCreate,
    db: Session = Depends(get_db),
    owned_interview: Interview = Depends(get_owned_interview)
):
    try:
        turn = submit_interview_answer(
            db=db,
            interview_id=interview_id,
            turn_id=turn_id,
            data=payload,
        )
    except InvalidStageTransition as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )

    if turn is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview or turn not found",
        )

    return {
        "id": str(turn.id),
        "interview_id": str(turn.interview_id),
        "stage": turn.stage,
        "sequence_number": turn.sequence_number,
        "question_text": turn.question_text,
        "answer_options": turn.answer_options,
        "candidate_answer": turn.candidate_answer,
        "created_at": turn.created_at,
    }

@router.get(
    "/interviews/{interview_id}/turns",
    response_model=list[InterviewTurnResponse],
)
def get_interview_turns(
    interview_id: UUID,
    db: Session = Depends(get_db),
    accessible_interview: Interview = Depends(get_accessible_interview)
):
    turns = list_interview_turns(
        db=db,
        interview_id=interview_id,
    )

    if turns is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found",
        )

    return [
        {
            "id": str(turn.id),
            "interview_id": str(turn.interview_id),
            "stage": turn.stage,
            "sequence_number": turn.sequence_number,
            "question_text": turn.question_text,
            "answer_options": turn.answer_options,
            "candidate_answer": turn.candidate_answer,
            "created_at": turn.created_at,
            "score": turn.score,
            "relevance_score": turn.relevance_score,
            "evidence_score": turn.evidence_score,
            "completeness_score": turn.completeness_score,
            "feedback": turn.feedback,
            "evaluated_at": turn.evaluated_at,
        }
        for turn in turns]

@router.post(
    "/interviews/{interview_id}/turns/{turn_id}/evaluate",
    response_model=InterviewTurnEvaluationResponse,
)
def evaluate_interview_turn_endpoint(
    interview_id: UUID,
    turn_id: UUID,
    payload: InterviewTurnEvaluationCreate,
    db: Session = Depends(get_db),
    report_interview: Interview = Depends(get_report_interview)
):
    try:
        turn = evaluate_interview_turn(
            db=db,
            interview_id=interview_id,
            turn_id=turn_id,
            data=payload,
        )
    except InvalidStageTransition as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )

    if turn is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview or turn not found",
        )

    return {
        "id": str(turn.id),
        "interview_id": str(turn.interview_id),
        "score": turn.score,
        "feedback": turn.feedback,
        "evaluated_at": turn.evaluated_at,
    }

@router.get(
    "/interviews/{interview_id}/summary",
    response_model=InterviewSummaryResponse,
)
def get_interview_summary_endpoint(
    interview_id: UUID,
    db: Session = Depends(get_db),
    report_interview: Interview = Depends(get_report_interview)
):
    summary = get_interview_summary(
        db=db,
        interview_id=interview_id,
    )

    if summary is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found",
        )

    interview = summary["interview"]

    return {
        "interview_id": str(interview.id),
        "status": interview.status,
        "current_stage": interview.current_stage,
        "total_turns": summary["total_turns"],
        "answered_turns": summary["answered_turns"],
        "evaluated_turns": summary["evaluated_turns"],
        "average_score": summary["average_score"],
    }

@router.get(
    "/reports/interviews/{interview_id}/turns",
    response_model=list[InterviewReportTurnResponse],
)
def get_interview_report_turns_endpoint(
    interview_id: UUID,
    db: Session = Depends(get_db),
    report_interview: Interview = Depends(get_report_interview),
):
    turns = list_interview_turns(db=db, interview_id=interview_id)
    if turns is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found",
        )

    return [
        {
            "id": str(turn.id),
            "interview_id": str(turn.interview_id),
            "stage": turn.stage,
            "sequence_number": turn.sequence_number,
            "question_text": turn.question_text,
            "candidate_answer": turn.candidate_answer,
            "score": turn.score,
            "relevance_score": turn.relevance_score,
            "evidence_score": turn.evidence_score,
            "completeness_score": turn.completeness_score,
            "feedback": turn.feedback,
            "evaluated_at": turn.evaluated_at,
        }
        for turn in turns
    ]


@router.get(
    "/interviews/{interview_id}/next-question-plan",
    response_model=AdaptiveQuestionPlanResponse,
)
def get_adaptive_question_plan_endpoint(
    interview_id: UUID,
    db: Session = Depends(get_db),
    report_interview: Interview = Depends(get_report_interview)
):
    try:
        plan = get_adaptive_question_plan(
            db=db,
            interview_id=interview_id,
        )
    except InvalidStageTransition as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )

    if plan is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found",
        )

    interview = plan["interview"]

    return {
        "interview_id": str(interview.id),
        "current_stage": interview.current_stage,
        "recommended_difficulty": plan["recommended_difficulty"],
        "reason": plan["reason"],
    }

@router.post(
    "/interviews/{interview_id}/generate-question",
    response_model=InterviewTurnResponse,
)
@limiter.limit("10/minute")
def generate_ai_question_endpoint(
    interview_id: UUID,
    request: Request,
    payload: ResumeContextRequest | None = None,
    db: Session = Depends(get_db),
    owned_interview: Interview = Depends(get_owned_interview)
):
    try:
        turn = generate_ai_interview_turn(
            db=db,
            interview_id=interview_id,
            resume_text=payload.resume_text if payload else None,
        )
    except InvalidStageTransition as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )
    except GeminiGenerationError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        )

    if turn is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found",
        )

    return {
    "id": str(turn.id),
    "interview_id": str(turn.interview_id),
    "stage": turn.stage,
    "sequence_number": turn.sequence_number,
    "question_text": turn.question_text,
    "answer_options": turn.answer_options,
    "candidate_answer": turn.candidate_answer,
    "created_at": turn.created_at}

@router.post(
    "/interviews/{interview_id}/turns/{turn_id}/evaluate-ai",
    response_model=InterviewAIEvaluationResponse,
)
@limiter.limit("10/minute")
def evaluate_ai_interview_turn_endpoint(
    interview_id: UUID,
    turn_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    owned_interview: Interview = Depends(get_owned_interview)
):
    try:
        turn = evaluate_ai_interview_turn(
            db=db,
            interview_id=interview_id,
            turn_id=turn_id,
        )
    except InvalidStageTransition as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )
    except GeminiEvaluationError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        )

    if turn is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview or turn not found",
        )

    return {
        "id": str(turn.id),
        "interview_id": str(turn.interview_id),
        "message": "Answer evaluated successfully",
        "score": turn.score,
        "relevance_score": turn.relevance_score,
        "evidence_score": turn.evidence_score,
        "completeness_score": turn.completeness_score,
        "feedback": turn.feedback,
        "evaluated_at": turn.evaluated_at,
    }


@router.post(
    "/interviews/{interview_id}/turns/{turn_id}/suggest-answer",
    response_model=InterviewAnswerSuggestion,
)
@limiter.limit("10/hour")
async def suggest_interview_answer_endpoint(
    interview_id: UUID,
    turn_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    owned_interview: Interview = Depends(get_owned_interview),
):
    turn = (
        db.query(InterviewTurn)
        .filter(
            InterviewTurn.id == turn_id,
            InterviewTurn.interview_id == interview_id,
        )
        .first()
    )
    if turn is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview turn not found",
        )
    if turn.candidate_answer is None or turn.score is None or not turn.feedback:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Submit and review the answer before requesting a suggestion",
        )

    try:
        return await run_in_threadpool(
            suggest_stronger_answer,
            role=owned_interview.role,
            stage=turn.stage,
            difficulty=owned_interview.difficulty,
            question=turn.question_text,
            candidate_answer=turn.candidate_answer,
            evaluation_feedback=turn.feedback,
        )
    except AnswerSuggestionUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except AnswerSuggestionError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc


@router.post("/interviews/{interview_id}/turns/{turn_id}/submissions",
             response_model = CodingSubmissionResponse)
@limiter.limit("10/minute")
def create_coding_submission_endpoint(interview_id : UUID,
                                      turn_id : UUID,
                                      request: Request,
                                      payload: CodingSubmissionCreate,
                                      db : Session = Depends(get_db),
                                      owned_interview: Interview = Depends(get_owned_interview)):

    try : submission = create_coding_submission(
        db=db,
        interview_id=interview_id,
        turn_id=turn_id,
        data=payload)

    except InvalidStageTransition as exc:
        raise HTTPException(status_code = status.HTTP_409_CONFLICT,
                            detail=str(exc))

    if submission is None:
        raise HTTPException(
            status_code = status.HTTP_404_NOT_FOUND,
            detail="Interview or coding turn not found")

    return{
        "id": str(submission.id ),
        "interview_id": str(submission.interview_id),
        "turn_id": str(submission.turn_id),
        "language": submission.language,
        "source_code": submission.source_code,
        "execution_status": submission.execution_status,
        "stdout":submission.stdout,
        "stderr": submission.stderr,
        "score": submission.score,
        "created_at": submission.created_at

        }

@router.get("/interviews/{interview_id}/turns/{turn_id}/submissions/{submission_id}",
            response_model = CodingSubmissionResponse)
def get_coding_submission_endpoint(interview_id : UUID,
                                   turn_id : UUID,
                                   submission_id : UUID,
                                   db : Session = Depends(get_db),
                                   owned_interview : Interview = Depends(get_owned_interview)):

    submission = get_coding_submission(
        db = db,
        interview_id=interview_id,
        turn_id=turn_id,
        submission_id=submission_id)

    if submission is None:
        raise HTTPException(status_code = status.HTTP_404_NOT_FOUND,
                            detail = "Coding Submission Not Forund")
    return{
        "id": str(submission.id),
        "interview_id": str(submission.interview_id),
        "turn_id": str(submission.turn_id),
        "language": submission.language,
        "source_code": submission.source_code,
        "execution_status": submission.execution_status,
        "stdout":submission.stdout,
        "stderr":submission.stderr,
        "score" : submission.score,
        "created_at" : submission.created_at
    }

@router.post("/interviews/{interview_id}/turns/{turn_id}/submissions/""{submission_id}/execute",
             response_model=CodingSubmissionResponse)
@limiter.limit("5/minute")
def execute_coding_submission_endpoint(interview_id: UUID,
                                       turn_id: UUID,
                                       submission_id: UUID,
                                       request: Request,
                                       db: Session = Depends(get_db),
                                       owned_interview: Interview = Depends(get_owned_interview)):
    try:
        submission = execute_coding_submission(
            db=db,
            interview_id=interview_id,
            turn_id=turn_id,
            submission_id=submission_id)
    except InvalidStageTransition as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc))
    except (Judge0ConfigurationError,
            Judge0RequestError) as exc:

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Code execution service is unavailable") from exc

    if submission is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Coding submission not found")

    return {
        "id": str(submission.id),
        "interview_id": str(submission.interview_id),
        "turn_id": str(submission.turn_id),
        "language": submission.language,
        "source_code": submission.source_code,
        "execution_status": submission.execution_status,
        "stdout": submission.stdout,
        "stderr": submission.stderr,
        "score": submission.score,
        "created_at": submission.created_at,
    }

@router.post( "/interviews/{interview_id}/turns/{turn_id}/submissions/"
             "{submission_id}/refresh",
             response_model=CodingSubmissionResponse)
@limiter.limit("30/minute")
def refresh_coding_submission_endpoint(
    interview_id : UUID,
    turn_id : UUID,
    submission_id : UUID,
    request: Request,
    db : Session = Depends(get_db),
    owned_interview: Interview= Depends(get_owned_interview)):


    try:

        submission = refresh_coding_submission_execution(db=db,
                                                        interview_id= interview_id,
                                                        turn_id = turn_id,
                                                        submission_id = submission_id)
    except InvalidStageTransition as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
            detail=str(exc))
    except (Judge0ConfigurationError,
            Judge0RequestError) as exc:
        raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Code execution service is unavailable") from exc
    if submission is None :
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                        detail="Coding submission is not found")

    return {
        "id": str(submission.id),
        "interview_id": str(submission.interview_id),
        "turn_id": str(submission.turn_id),
        "language": submission.language,
        "source_code": submission.source_code,
        "execution_status": submission.execution_status,
        "stdout": submission.stdout,
        "stderr": submission.stderr,
        "score": submission.score,
        "created_at": submission.created_at}
