from fastapi import APIRouter, Depends, HTTPException , status
from sqlalchemy.orm import Session
from uuid import UUID
from app.schemas.interview import (InterviewCreate,InterviewLifecycleResponse,
                                   InterviewResponse,InterviewStageResponse,InterviewStageUpdate , InterviewTurnEvaluationCreate, InterviewTurnEvaluationResponse,InterviewSummaryResponse)
from app.core.database import get_db
from app.interview.service import create_interview as create_interview_service,advance_interview_stage,get_interview_summary, get_adaptive_question_plan
from app.interview.state_machine import InvalidStageTransition
from app.interview.state_machine import InvalidStageTransition
from app.interview.service import (advance_interview_stage,change_interview_status,
                                   create_interview as create_interview_service, submit_interview_answer, evaluate_interview_turn)
from app.schemas.interview import (InterviewStageResponse, InterviewStageUpdate, InterviewAnswerCreate)
from app.interview.service import create_interview_turn, list_interview_turns
from app.schemas.interview import InterviewTurnCreate, InterviewTurnResponse, AdaptiveQuestionPlanResponse

router = APIRouter()


@router.post("/interviews", response_model=InterviewResponse)
async def create_interview_endpoint(
    interview: InterviewCreate,
    db: Session = Depends(get_db)
):
    created_interview = create_interview_service(
        db=db,
        data=interview
    )

    return {
        "message": "Interview Created Successfully",
        "id" : str(created_interview.id),
        "role": created_interview.role,
        "difficulty": created_interview.difficulty,
        "status" : created_interview.status,
        "coding_required" : created_interview.coding_required,
        "current_stage" : created_interview.current_stage

    }

@router.patch(
    "/interviews/{interview_id}/stage",
    response_model=InterviewStageResponse
)
def update_interview_stage(
    interview_id: UUID,
    payload: InterviewStageUpdate,
    db: Session = Depends(get_db)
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
        "current_stage": interview.current_stage
    }


@router.post(
    "/interviews/{interview_id}/pause",
    response_model=InterviewLifecycleResponse
)
def pause_interview(
    interview_id: UUID,
    db: Session = Depends(get_db)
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
        "current_stage": interview.current_stage
    }

@router.post(
    "/interviews/{interview_id}/cancel",
    response_model = InterviewLifecycleResponse
)
def cancel_interview(interview_id : UUID,
                     db: Session = Depends(get_db)):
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
        "current_stage": interview.current_stage
    }
@router.post(
    "/interviews/{interview_id}/turns",
    response_model=InterviewTurnResponse
)
def create_interview_turn_endpoint(
    interview_id: UUID,
    payload: InterviewTurnCreate,
    db: Session = Depends(get_db)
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
            "candidate_answer": turn.candidate_answer,
            "created_at": turn.created_at,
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
    "/interviews/{interview_id}/next-question-plan",
    response_model=AdaptiveQuestionPlanResponse,
)
def get_adaptive_question_plan_endpoint(
    interview_id: UUID,
    db: Session = Depends(get_db),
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