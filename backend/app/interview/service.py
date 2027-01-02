from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.interview import Interview
from app.interview.enums import InterviewStage, InterviewStatus
from app.interview.state_machine import (validate_lifecycle_transition,validate_stage_transition,)
from app.interview.question_generator import(generate_interview_question, GeminiGenerationError)
from app.interview.practice_questions import get_practice_question
from app.interview.answer_evaluator import evaluate_interview_answer
from uuid import UUID
from app.interview.state_machine import (InvalidStageTransition,validate_lifecycle_transition,
                                         validate_stage_transition)
from app.models.interview_turn import InterviewTurn
from app.models.coding_submission import CodingSubmission
from app.models.company_pattern import CompanyPattern
from app.schemas.coding_submission import CodingSubmissionCreate
from app.schemas.interview import InterviewCreate, InterviewTurnCreate,InterviewAnswerCreate, InterviewTurnEvaluationCreate
from datetime import datetime, timedelta, timezone
from app.interview.judge0_client import (
    Judge0ConfigurationError,
    Judge0RequestError,
    get_judge0_submission,
    submit_code_to_judge0

)
CODING_ROLES = {
    "python developer",
    "java developer",
    "c++ developer",
    "backend developer",
    "full stack developer",
    "frontend developer",
    "data scientist",
    "machine learning engineer"
}



def create_interview(
    db: Session,
    data: InterviewCreate,
    user_id: UUID,
    college_id: UUID,
):
    normalized_role = data.role.strip().casefold()
    company_pattern = None
    if data.company_pattern_id is not None:
        company_pattern = db.get(CompanyPattern, data.company_pattern_id)
        if company_pattern is None or company_pattern.published_sections is None:
            raise InvalidStageTransition("The selected company pattern is not published")
        pattern_sections = company_pattern.published_sections
        pattern_total_seconds = sum(section["time_limit_seconds"] for section in pattern_sections)
        if pattern_total_seconds > 14_400:
            raise InvalidStageTransition("The selected company pattern exceeds the four-hour session limit")
        section_type = "COMBINED"
        coding_required = any(section["section_type"] == "DSA" for section in pattern_sections)
        interview_mode = "STANDARD"
        time_limit_seconds = pattern_total_seconds
    elif data.section_type is not None:
        section_type = data.section_type.value
        coding_required = section_type in {"DSA", "COMBINED"}
        interview_mode = "CODING" if section_type == "DSA" else "STANDARD"
        time_limit_seconds = data.time_limit_seconds
    else:
        coding_required = (
            data.interview_mode == "CODING"
            if data.interview_mode is not None
            else normalized_role in CODING_ROLES
        )
        interview_mode = (
            data.interview_mode.value
            if data.interview_mode
            else "CODING" if coding_required else "STANDARD"
        )
        # Older clients only tell us whether coding is required. Keep those
        # sessions in the full technical interview flow; standalone DSA is an
        # explicit section selection from newer clients.
        section_type = "TECHNICAL"
        time_limit_seconds = data.time_limit_seconds
    interview = Interview(user_id=user_id, college_id=college_id, role=data.role.strip(),
                          difficulty = data.difficulty.value,
                          coding_required=coding_required,
                          interview_mode=interview_mode,
                          section_type=section_type,
                          time_limit_seconds=time_limit_seconds,
                          company_pattern_id=company_pattern.id if company_pattern else None,
                          company_pattern_version=company_pattern.version if company_pattern else None,
                          company_pattern_sections=company_pattern.published_sections if company_pattern else None)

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
    coding_turns_completed = (
        db.query(InterviewTurn)
        .filter(
            InterviewTurn.interview_id == interview_id,
            InterviewTurn.stage == InterviewStage.CODING.value,
            InterviewTurn.score.isnot(None),
        )
        .count()
    )
    practice_turns_completed = (
        db.query(InterviewTurn)
        .filter(
            InterviewTurn.interview_id == interview_id,
            InterviewTurn.stage == interview.current_stage,
            InterviewTurn.score.isnot(None),
        )
        .count()
    )
    validate_stage_transition(
        interview,
        next_stage,
        coding_turns_completed=coding_turns_completed,
        practice_turns_completed=practice_turns_completed,
    )
    pattern_section = None
    if interview.company_pattern_sections and next_stage not in {
        InterviewStage.CLOSING,
        InterviewStage.COMPLETED,
    }:
        pattern_section = next(
            (
                section
                for section in interview.company_pattern_sections
                if {
                    "APTITUDE": InterviewStage.APTITUDE,
                    "REASONING": InterviewStage.REASONING,
                    "DSA": InterviewStage.CODING,
                    "TECHNICAL": InterviewStage.TECHNICAL,
                    "HR": InterviewStage.HR,
                }.get(section["section_type"]) == next_stage
            ),
            None,
        )
    if pattern_section is not None:
        interview.deadline_at = datetime.now(timezone.utc) + timedelta(
            seconds=pattern_section["time_limit_seconds"]
        )
    elif interview.company_pattern_sections:
        interview.deadline_at = None
    elif (
        interview.current_stage == InterviewStage.SETUP.value
        and interview.time_limit_seconds is not None
        and interview.deadline_at is None
    ):
        interview.deadline_at = datetime.now(timezone.utc) + timedelta(
            seconds=interview.time_limit_seconds
        )
    interview.current_stage = next_stage.value

    if next_stage == InterviewStage.COMPLETED:
        interview.status = InterviewStatus.COMPLETED.value
    else :
        interview.status = InterviewStatus.IN_PROGRESS.value
    db.commit()
    db.refresh(interview)

    return interview


def complete_interview(db: Session, interview_id: UUID):
    interview = db.get(Interview, interview_id)

    if interview is None:
        return None

    if interview.status not in {
        InterviewStatus.IN_PROGRESS.value,
        InterviewStatus.PAUSED.value,
    }:
        raise InvalidStageTransition(
            "Only an active or paused interview can be completed"
        )

    if (
        interview.deadline_at is not None
        and datetime.now(timezone.utc) >= interview.deadline_at
    ):
        if interview.company_pattern_sections:
            return _advance_expired_company_section(db, interview)
        interview.status = InterviewStatus.COMPLETED.value
        interview.current_stage = InterviewStage.COMPLETED.value
        db.commit()
        db.refresh(interview)
        return interview

    if interview.status == InterviewStatus.PAUSED.value:
        raise InvalidStageTransition(
            "Resume the interview before completing it"
        )

    turns = (
        db.query(InterviewTurn)
        .filter(InterviewTurn.interview_id == interview_id)
        .all()
    )

    if not turns:
        raise InvalidStageTransition(
            "Answer and evaluate at least one question before completing"
        )

    if any(
        turn.candidate_answer is None or turn.evaluated_at is None
        for turn in turns
    ):
        raise InvalidStageTransition(
            "Answer and evaluate all questions before completing"
        )

    interview.status = InterviewStatus.COMPLETED.value
    interview.current_stage = InterviewStage.COMPLETED.value
    db.commit()
    db.refresh(interview)

    return interview


def _advance_expired_company_section(db: Session, interview: Interview) -> Interview:
    section_to_stage = {
        "APTITUDE": InterviewStage.APTITUDE,
        "REASONING": InterviewStage.REASONING,
        "DSA": InterviewStage.CODING,
        "TECHNICAL": InterviewStage.TECHNICAL,
        "HR": InterviewStage.HR,
    }
    current_stage = InterviewStage(interview.current_stage)
    current_index = next(
        (
            index
            for index, section in enumerate(interview.company_pattern_sections or [])
            if section_to_stage.get(section["section_type"]) == current_stage
        ),
        None,
    )
    if current_index is None or current_index + 1 >= len(interview.company_pattern_sections or []):
        interview.status = InterviewStatus.COMPLETED.value
        interview.current_stage = InterviewStage.COMPLETED.value
        interview.deadline_at = None
    else:
        next_section = interview.company_pattern_sections[current_index + 1]
        interview.current_stage = section_to_stage[next_section["section_type"]].value
        interview.deadline_at = datetime.now(timezone.utc) + timedelta(
            seconds=next_section["time_limit_seconds"]
        )
        db.query(InterviewTurn).filter(
            InterviewTurn.interview_id == interview.id,
            InterviewTurn.stage == current_stage.value,
            InterviewTurn.candidate_answer.is_(None),
        ).delete(synchronize_session=False)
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

    if (
        target_status == InterviewStatus.IN_PROGRESS
        and interview.deadline_at is not None
        and datetime.now(timezone.utc) >= interview.deadline_at
    ):
        if interview.company_pattern_sections:
            interview = _advance_expired_company_section(db, interview)
            if interview.status == InterviewStatus.COMPLETED.value:
                return interview
            interview.status = InterviewStatus.IN_PROGRESS.value
            db.commit()
            db.refresh(interview)
            return interview
        interview.status = InterviewStatus.COMPLETED.value
        interview.current_stage = InterviewStage.COMPLETED.value
        db.commit()
        db.refresh(interview)
        return interview

    validate_lifecycle_transition(interview, target_status)
    interview.status = target_status.value
    db.commit()
    db.refresh(interview)

    return interview


def _expire_due_interviews(db: Session, user_id: UUID | None = None) -> None:
    query = db.query(Interview).filter(
        Interview.status.in_(
            [InterviewStatus.IN_PROGRESS.value, InterviewStatus.PAUSED.value]
        ),
        Interview.deadline_at.isnot(None),
        Interview.deadline_at <= datetime.now(timezone.utc),
    )
    if user_id is not None:
        query = query.filter(Interview.user_id == user_id)

    expired = query.all()
    if not expired:
        return

    for interview in expired:
        if interview.company_pattern_sections:
            _advance_expired_company_section(db, interview)
            continue
        interview.status = InterviewStatus.COMPLETED.value
        interview.current_stage = InterviewStage.COMPLETED.value
    db.commit()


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
        .filter(InterviewTurn.interview_id == interview_id).scalar())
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
    data: InterviewAnswerCreate):
    interview = db.get(Interview, interview_id)

    if interview is None:
        return None
    if interview.status != InterviewStatus.IN_PROGRESS.value:
        raise InvalidStageTransition("Answers can only be submitted for an IN_PROGRESS interview")

    turn = (db.query(InterviewTurn).filter(InterviewTurn.id == turn_id,
            InterviewTurn.interview_id == interview_id).first())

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
    data: InterviewTurnEvaluationCreate,):
    interview = db.get(Interview, interview_id)

    if interview is None:
        return None
    turn = (
        db.query(InterviewTurn).filter(InterviewTurn.id == turn_id,
            InterviewTurn.interview_id == interview_id).first())

    if turn is None:
        return None
    if turn.candidate_answer is None:
        raise InvalidStageTransition("An answer must be submitted before evaluation")
    if turn.score is not None:
        raise InvalidStageTransition("This turn has already been evaluated")

    turn.score = data.score
    turn.feedback = data.feedback
    turn.evaluated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(turn)

    return turn




def get_interview_summary(db: Session,
                          interview_id: UUID,):
    interview = db.get(Interview, interview_id)

    if interview is None:
        return None
    turns = (db.query(InterviewTurn).filter(InterviewTurn.interview_id == interview_id)
        .order_by(InterviewTurn.sequence_number).all())

    answered_turns = [
        turn
        for turn in turns
        if turn.candidate_answer is not None]
    evaluated_turns = [
        turn
        for turn in turns
        if turn.score is not None]

    average_score = None

    if evaluated_turns:
        average_score = round(
            sum(turn.score for turn in evaluated_turns)
            / len(evaluated_turns),
            2 )

    return {
        "interview": interview,
        "total_turns": len(turns),
        "answered_turns": len(answered_turns),
        "evaluated_turns": len(evaluated_turns),
        "average_score": average_score,
    }



def get_adaptive_question_plan(
    db: Session,
    interview_id: UUID):
    summary = get_interview_summary(
        db=db,
        interview_id=interview_id )

    if summary is None:
        return None
    interview = summary["interview"]

    if interview.status != InterviewStatus.IN_PROGRESS.value:
        raise InvalidStageTransition("Question planning requires an IN_PROGRESS interview")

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
    resume_text: str | None = None,
):
    interview = db.get(Interview, interview_id)

    if interview is None:
        return None

    if interview.status != InterviewStatus.IN_PROGRESS.value:
        raise InvalidStageTransition("AI questions can only be generated for an IN_PROGRESS interview")

    last_turn = (db.query(InterviewTurn)
        .filter(InterviewTurn.interview_id == interview_id)
        .order_by(InterviewTurn.sequence_number.desc())
        .first())

    if last_turn is not None and last_turn.candidate_answer is None:
        raise InvalidStageTransition("Answer the previous question before generating a new one")

    previous_turns = (
        db.query(InterviewTurn)
        .filter(InterviewTurn.interview_id == interview_id)
        .order_by(InterviewTurn.sequence_number.asc())
        .all()
    )
    previous_questions = [turn.question_text for turn in previous_turns]

    practice_section = interview.current_stage if interview.section_type == "COMBINED" else interview.section_type
    if practice_section in {"APTITUDE", "REASONING"}:
        question = get_practice_question(
            practice_section,
            sum(1 for turn in previous_turns if turn.stage == practice_section) + 1,
        )
        created_turn = create_interview_turn(
            db=db,
            interview_id=interview_id,
            data=InterviewTurnCreate(question_text=question.question),
        )
        created_turn.answer_options = list(question.options)
        created_turn.correct_answer = question.answer
        created_turn.answer_explanation = question.explanation
        db.commit()
        db.refresh(created_turn)
        return created_turn

    plan = get_adaptive_question_plan(db=db, interview_id=interview_id)

    question_text = generate_interview_question(
        role=interview.role,
        stage=interview.current_stage,
        difficulty=plan["recommended_difficulty"],
        previous_questions=previous_questions,
        resume_text=resume_text,
    )

    payload = InterviewTurnCreate(question_text=question_text)

    return create_interview_turn(
        db=db,
        interview_id=interview_id,
        data=payload )

def evaluate_ai_interview_turn(
    db: Session,
    interview_id: UUID,
    turn_id: UUID ):
    interview = db.get(Interview, interview_id)

    if interview is None:
        return None

    turn = (db.query(InterviewTurn)
        .filter(
            InterviewTurn.id == turn_id,
            InterviewTurn.interview_id == interview_id )
        .first())

    if turn is None:
        return None

    if turn.candidate_answer is None:
        raise InvalidStageTransition("Submit an answer before AI evaluation")

    if turn.score is not None:
        raise InvalidStageTransition("This answer has already been evaluated")

    if turn.correct_answer is not None:
        is_correct = (
            turn.candidate_answer.strip().casefold()
            == turn.correct_answer.casefold()
        )
        turn.score = 10 if is_correct else 0
        turn.feedback = (
            f"Correct. {turn.answer_explanation}"
            if is_correct
            else f"Not quite. The correct answer is {turn.correct_answer}. "
            f"{turn.answer_explanation}"
        )
        turn.evaluated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(turn)
        return turn

    evaluation = evaluate_interview_answer(
        role=interview.role,
        stage=turn.stage,
        difficulty=interview.difficulty,
        question_text=turn.question_text,
        candidate_answer=turn.candidate_answer )

    turn.score = evaluation["score"]
    turn.relevance_score = evaluation["relevance_score"]
    turn.evidence_score = evaluation["evidence_score"]
    turn.completeness_score = evaluation["completeness_score"]
    turn.feedback = evaluation["feedback"]
    turn.evaluated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(turn)

    return turn

def user_interview_list(
        db : Session,
        user_id : UUID )-> list[Interview]:
    _expire_due_interviews(db, user_id)
    return (
        db.query(Interview)
        .filter(Interview.user_id == user_id)
        .all())


def get_candidate_dashboard(db : Session,
                            user_id : UUID) -> dict :
    _expire_due_interviews(db, user_id)
    total_interviews = (
        db.query(func.count(Interview.id)).filter(Interview.user_id == user_id)
        .scalar())

    active_interviews = (db.query(func.count(Interview.id)).filter(Interview.user_id == user_id,
                                                                   Interview.status.in_([
                                                                       InterviewStatus.IN_PROGRESS.value,
                                                                       InterviewStatus.PAUSED.value
                                                                   ]))
                                                                   .scalar()
    )
    completed_interviews = (db.query(func.count(Interview.id))
                            .filter(
                                Interview.user_id == user_id,
                                Interview.status == InterviewStatus.COMPLETED.value)
                                .scalar())
    total_answered_turns = (db.query(func.count(InterviewTurn.id))
                            .join(
                                Interview,
                                Interview.id == InterviewTurn.interview_id)
                                .filter(
                                    Interview.user_id == user_id,
                                    InterviewTurn.candidate_answer.isnot(None))
                                    .scalar())

    rubric_filter = (
        Interview.user_id == user_id,
        InterviewTurn.relevance_score.isnot(None),
        InterviewTurn.evidence_score.isnot(None),
        InterviewTurn.completeness_score.isnot(None),
    )
    rubric_row = (
        db.query(
            func.count(InterviewTurn.id),
            func.avg(InterviewTurn.relevance_score),
            func.avg(InterviewTurn.evidence_score),
            func.avg(InterviewTurn.completeness_score),
        )
        .join(Interview, Interview.id == InterviewTurn.interview_id)
        .filter(*rubric_filter)
        .one()
    )
    recent_rows = (
        db.query(
            Interview.id,
            Interview.role,
            Interview.created_at,
            func.count(InterviewTurn.id),
            func.avg(InterviewTurn.score),
            func.avg(InterviewTurn.relevance_score),
            func.avg(InterviewTurn.evidence_score),
            func.avg(InterviewTurn.completeness_score),
        )
        .join(InterviewTurn, InterviewTurn.interview_id == Interview.id)
        .filter(*rubric_filter)
        .group_by(Interview.id, Interview.role, Interview.created_at)
        .order_by(Interview.created_at.desc(), Interview.id.desc())
        .limit(5)
        .all()
    )

    def rounded(value):
        return round(float(value), 1) if value is not None else None

    return {
        "total_interviews": total_interviews or 0 ,
        "active_interviews": active_interviews or 0,
        "completed_interviews" : completed_interviews or 0,
        "total_answered_turns": total_answered_turns or 0,
        "rubric_averages": {
            "evaluated_answers": rubric_row[0] or 0,
            "relevance_score": rounded(rubric_row[1]),
            "evidence_score": rounded(rubric_row[2]),
            "completeness_score": rounded(rubric_row[3]),
        },
        "recent_progress": [
            {
                "interview_id": str(row[0]),
                "role": row[1],
                "created_at": row[2],
                "evaluated_answers": row[3],
                "overall_score": rounded(row[4]),
                "relevance_score": rounded(row[5]),
                "evidence_score": rounded(row[6]),
                "completeness_score": rounded(row[7]),
            }
            for row in reversed(recent_rows)
        ],
    }



def create_coding_submission(
        db :Session,
        interview_id : UUID,
        turn_id : UUID,
        data : CodingSubmissionCreate):

    interview = db.get(Interview, interview_id)

    if interview is None :
        return None

    if interview.status != InterviewStatus.IN_PROGRESS.value:
        raise InvalidStageTransition("Code can only be submitted for an IN_PROGRESS interview")

    if interview.current_stage != InterviewStage.CODING.value:
        raise InvalidStageTransition("Code can only be submitted during the CODING stage")

    turn = (db.query(InterviewTurn)
            .filter(InterviewTurn.id == turn_id,
                    InterviewTurn.interview_id == interview_id)
                    .first())

    if turn is None :
        return None

    if turn.stage != InterviewStage.CODING.value :
        raise InvalidStageTransition("This turn is not a coding question")

    submission = CodingSubmission(interview_id = interview_id,
                                  turn_id = turn_id,
                                  language = data.language,
                                  source_code = data.source_code,
                                  execution_status = "PENDING")

    db.add(submission)
    db.commit()
    db.refresh(submission)

    return submission

def get_coding_submission(db : Session,
                          interview_id : UUID,
                          turn_id : UUID,
                          submission_id : UUID):

    return(db.query(CodingSubmission)
           .filter(CodingSubmission.id == submission_id,
                   CodingSubmission.interview_id == interview_id,
                   CodingSubmission.turn_id == turn_id)
                   .first())

def execute_coding_submission(
    db: Session,
    interview_id: UUID,
    turn_id: UUID,
    submission_id: UUID):

    submission = (db.query(CodingSubmission)
                  .filter(CodingSubmission.id == submission_id,
                          CodingSubmission.interview_id == interview_id,
                          CodingSubmission.turn_id == turn_id)
                          .first())

    if submission is None:
        return None

    if submission.execution_status != "PENDING":
        raise InvalidStageTransition("Only a PENDING submission can be executed")

    try:
        judge0_token = submit_code_to_judge0(language=submission.language,
                                             source_code=submission.source_code)
    except (Judge0ConfigurationError,
            Judge0RequestError):
        raise

    submission.judge0_token = judge0_token
    submission.execution_status = "RUNNING"

    db.commit()
    db.refresh(submission)

    return submission

def refresh_coding_submission_execution(db: Session,
                                        interview_id: UUID,
                                        turn_id: UUID,
                                        submission_id:UUID):

    submission = (db.query(CodingSubmission)
                  .filter(CodingSubmission.id == submission_id,
                          CodingSubmission.interview_id == interview_id,
                          CodingSubmission.turn_id == turn_id)
                          .first())
    if submission is None:
        return None

    if submission.execution_status != "RUNNING":
        raise InvalidStageTransition("Only a RUNNING submission can be refreshed")

    if not submission.judge0_token:
        raise InvalidStageTransition("This submission has no Judge0 token")

    result = get_judge0_submission(submission.judge0_token)

    status_data = result.get("status")
    status_id = (status_data.get("id")
    if isinstance(status_data,dict) else None)

    if not isinstance(status_id,int):
        raise Judge0RequestError("Judge0 result has no valid status")

    stdout = result.get("stdout")
    stderr = result.get("stderr")

    submission.stdout = (stdout if isinstance(stdout, str) else None)
    submission.stderr = (stderr if isinstance(stderr, str) else None)

    if status_id in {1,2}:
        submission.execution_status = "RUNNING"
    elif status_id == 3:
        submission.execution_status = "SUCCEEDED"
    else:
        submission.execution_status = "FAILED"

    db.commit()
    db.refresh(submission)
    return submission
