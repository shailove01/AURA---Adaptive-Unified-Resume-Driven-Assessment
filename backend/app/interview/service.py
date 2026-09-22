from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.interview import Interview
from app.interview.enums import InterviewStage, InterviewStatus
from app.interview.state_machine import (validate_lifecycle_transition,validate_stage_transition,)
from app.interview.question_generator import(generate_interview_question, GeminiGenerationError)
from uuid import UUID
from app.interview.state_machine import (InvalidStageTransition,validate_lifecycle_transition,
                                         validate_stage_transition)
from app.models.interview_turn import InterviewTurn
from app.schemas.interview import InterviewCreate, InterviewTurnCreate,InterviewAnswerCreate, InterviewTurnEvaluationCreate
from datetime import datetime, timezone
CODING_ROLES = {
    "Python Developer",
    "Java Developer",
    "C++ Developer",
    "Backend Developer",
    "Full Stack Developer",
    "Frontend Developer",
    "Data Scientist",
    "Machine Learning Engineer"
}

def create_interview(db: Session, data: InterviewCreate):
    coding_required = data.role in CODING_ROLES
    interview = Interview(role = data.role,
                          difficulty = data.difficulty.value,
                          coding_required=coding_required)

    db.add(interview)
    db.commit()
    db.refresh(interview)

    return interview

def advance_interview_stage(
        db : Session,
        interview_id : UUID, next_stage: InterviewStage):
    interview = db.get(Interview, interview_id)

    if interview is None:
        return None

    validate_stage_transition(interview, next_stage)
    interview.current_stage = next_stage.value

    if next_stage == InterviewStage.COMPLETED:
        interview.status = InterviewStatus.COMPLETED.value

    else :
        interview.status = InterviewStatus.IN_PROGRESS.value

    db.commit()
    db.refresh(interview)

    return interview
def change_interview_status(
    db: Session,
    interview_id: UUID,
    target_status: InterviewStatus):
    interview = db.get(Interview, interview_id)

    if interview is None:
        return None

    validate_lifecycle_transition(interview, target_status)
    interview.status = target_status.value

    db.commit()
    db.refresh(interview)
    return interview


def create_interview_turn(
    db: Session,
    interview_id: UUID,
    data: InterviewTurnCreate,):
    interview = db.get(Interview, interview_id)
    if interview is None:
        return None

    if interview.status != InterviewStatus.IN_PROGRESS.value:
        raise InvalidStageTransition("Questions can only be created for an IN_PROGRESS interview")

    last_sequence_number = (db.query(func.max(InterviewTurn.sequence_number))
        .filter(InterviewTurn.interview_id == interview_id)
        .scalar())

    next_sequence_number = (last_sequence_number or 0) + 1

    turn = InterviewTurn(interview_id=interview.id,stage=interview.current_stage,
                         sequence_number=next_sequence_number,
                         question_text=data.question_text)

    db.add(turn)
    db.commit()
    db.refresh(turn)

    return turn

def submit_interview_answer(
    db: Session,
    interview_id: UUID,
    turn_id: UUID,
    data: InterviewAnswerCreate
):
    interview = db.get(Interview, interview_id)

    if interview is None:
        return None

    if interview.status != InterviewStatus.IN_PROGRESS.value:
        raise InvalidStageTransition(
            "Answers can only be submitted for an IN_PROGRESS interview"
        )

    turn = (
        db.query(InterviewTurn)
        .filter(
            InterviewTurn.id == turn_id,
            InterviewTurn.interview_id == interview_id
        )
        .first()
    )

    if turn is None:
        return None

    if turn.candidate_answer is not None:
        raise InvalidStageTransition(
            "An answer has already been submitted for this turn")

    turn.candidate_answer = data.candidate_answer

    db.commit()
    db.refresh(turn)

    return turn


def list_interview_turns(
        db : Session,
        interview_id : UUID):
    interview = db.get(Interview, interview_id)

    if interview is None :
        return None

    return (db.query(InterviewTurn)
            .filter(InterviewTurn.interview_id==interview_id)
            .order_by(InterviewTurn.sequence_number)
            .all())


def evaluate_interview_turn(
    db: Session,
    interview_id: UUID,
    turn_id: UUID,
    data: InterviewTurnEvaluationCreate,
):
    interview = db.get(Interview, interview_id)

    if interview is None:
        return None

    turn = (
        db.query(InterviewTurn)
        .filter(
            InterviewTurn.id == turn_id,
            InterviewTurn.interview_id == interview_id,
        )
        .first()
    )

    if turn is None:
        return None

    if turn.candidate_answer is None:
        raise InvalidStageTransition(
            "An answer must be submitted before evaluation"
        )

    if turn.score is not None:
        raise InvalidStageTransition(
            "This turn has already been evaluated"
        )

    turn.score = data.score
    turn.feedback = data.feedback
    turn.evaluated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(turn)

    return turn

def get_interview_summary(
    db: Session,
    interview_id: UUID,
):
    interview = db.get(Interview, interview_id)

    if interview is None:
        return None

    turns = (
        db.query(InterviewTurn)
        .filter(InterviewTurn.interview_id == interview_id)
        .order_by(InterviewTurn.sequence_number)
        .all()
    )

    answered_turns = [
        turn
        for turn in turns
        if turn.candidate_answer is not None
    ]

    evaluated_turns = [
        turn
        for turn in turns
        if turn.score is not None
    ]

    average_score = None

    if evaluated_turns:
        average_score = round(
            sum(turn.score for turn in evaluated_turns)
            / len(evaluated_turns),
            2,
        )

    return {
        "interview": interview,
        "total_turns": len(turns),
        "answered_turns": len(answered_turns),
        "evaluated_turns": len(evaluated_turns),
        "average_score": average_score,
    }

def get_adaptive_question_plan(
    db: Session,
    interview_id: UUID,
):
    summary = get_interview_summary(
        db=db,
        interview_id=interview_id,
    )

    if summary is None:
        return None

    interview = summary["interview"]

    if interview.status != InterviewStatus.IN_PROGRESS.value:
        raise InvalidStageTransition(
            "Question planning requires an IN_PROGRESS interview"
        )

    average_score = summary["average_score"]

    if average_score is None:
        recommended_difficulty = interview.difficulty
        reason = "No evaluated answers yet; using requested difficulty."

    elif average_score >= 8:
        recommended_difficulty = "ADVANCED"
        reason = "Strong recent performance."

    elif average_score >= 5:
        recommended_difficulty = "INTERMEDIATE"
        reason = "Moderate recent performance."

    else:
        recommended_difficulty = "BEGINNER"
        reason = "Lower recent score; reducing difficulty."

    return {
        "interview": interview,
        "recommended_difficulty": recommended_difficulty,
        "reason": reason,
    }

def generate_ai_interview_turn(
    db: Session,
    interview_id: UUID,
):
    interview = db.get(Interview, interview_id)

    if interview is None:
        return None

    if interview.status != InterviewStatus.IN_PROGRESS.value:
        raise InvalidStageTransition(
            "AI questions can only be generated for an IN_PROGRESS interview"
        )

    last_turn = (
        db.query(InterviewTurn)
        .filter(InterviewTurn.interview_id == interview_id)
        .order_by(InterviewTurn.sequence_number.desc())
        .first()
    )

    if last_turn is not None and last_turn.candidate_answer is None:
        raise InvalidStageTransition(
            "Answer the previous question before generating a new one"
        )

    previous_questions = [
        turn.question_text
        for turn in db.query(InterviewTurn)
        .filter(InterviewTurn.interview_id == interview_id)
        .order_by(InterviewTurn.sequence_number.asc())
        .all()
    ]

    plan = get_adaptive_question_plan(db=db, interview_id=interview_id)

    question_text = generate_interview_question(
        role=interview.role,
        stage=interview.current_stage,
        difficulty=plan["recommended_difficulty"],
        previous_questions=previous_questions,
    )

    payload = InterviewTurnCreate(question_text=question_text)

    return create_interview_turn(
        db=db,
        interview_id=interview_id,
        data=payload,
    )