from sqlalchemy import func
from sqlalchemy.orm import Session

from app.interview.enums import InterviewStatus
from app.models.interview import Interview
from app.models.interview_turn import InterviewTurn
from app.models.user import User


def get_admin_dashboard(db: Session) -> dict:
    total_users = db.query(func.count(User.id)).scalar()

    active_users = (db.query(func.count(User.id))
                    .filter(User.is_active.is_(True))
                    .scalar())

    total_interviews = db.query(func.count(Interview.id)).scalar()

    active_interviews = (db.query(func.count(Interview.id))
                         .filter(Interview.status.in_([InterviewStatus.IN_PROGRESS.value,
                                                       InterviewStatus.PAUSED.value]))
                                                       .scalar())

    completed_interviews = (db.query(func.count(Interview.id))
                            .filter(Interview.status == InterviewStatus.COMPLETED.value)
                            .scalar())

    total_answered_turns = (db.query(func.count(InterviewTurn.id))
                            .filter(InterviewTurn.candidate_answer.isnot(None))
                            .scalar())

    average_score = (db.query(func.avg(InterviewTurn.score))
                     .filter(InterviewTurn.score.isnot(None))
                     .scalar())

    return {
        "total_users": total_users or 0,
        "active_users": active_users or 0,
        "total_interviews": total_interviews or 0,
        "active_interviews": active_interviews or 0,
        "completed_interviews": completed_interviews or 0,
        "total_answered_turns": total_answered_turns or 0,
        "average_score": (round(float(average_score), 2)
                          if average_score is not None
                          else None)}