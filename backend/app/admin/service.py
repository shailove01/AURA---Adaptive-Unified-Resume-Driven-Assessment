from uuid import UUID

from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.interview.enums import InterviewStatus
from app.models.interview import Interview
from app.models.interview_turn import InterviewTurn
from app.models.user import User


def get_admin_dashboard(db: Session, college_id: UUID) -> dict:
    total_users = (
        db.query(func.count(User.id))
        .filter(User.college_id == college_id)
        .filter(User.is_platform_owner.is_(False))
        .scalar()
    )

    active_users = (db.query(func.count(User.id))
                    .filter(User.is_active.is_(True))
                    .filter(User.college_id == college_id)
                    .filter(User.is_platform_owner.is_(False))
                    .scalar())

    total_interviews = (db.query(func.count(Interview.id))
                        .filter(Interview.college_id == college_id)
                        .scalar())

    active_interviews = (db.query(func.count(Interview.id))
                         .filter(Interview.status.in_([InterviewStatus.IN_PROGRESS.value,
                                                       InterviewStatus.PAUSED.value]))
                         .filter(Interview.college_id == college_id)
                                                       .scalar())

    completed_interviews = (db.query(func.count(Interview.id))
                            .filter(Interview.status == InterviewStatus.COMPLETED.value)
                            .filter(Interview.college_id == college_id)
                            .scalar())

    total_answered_turns = (db.query(func.count(InterviewTurn.id))
                            .join(Interview, Interview.id == InterviewTurn.interview_id)
                            .filter(Interview.college_id == college_id)
                            .filter(InterviewTurn.candidate_answer.isnot(None))
                            .scalar())

    average_score = (db.query(func.avg(InterviewTurn.score))
                     .join(Interview, Interview.id == InterviewTurn.interview_id)
                     .filter(Interview.college_id == college_id)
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


def list_admin_candidates(
    db: Session,
    *,
    college_id: UUID,
    search: str | None,
    limit: int,
    offset: int,
) -> dict:
    candidates_query = db.query(User).filter(
        User.is_active.is_(True),
        User.is_admin.is_(False),
        User.is_faculty.is_(False),
        User.college_id == college_id,
        User.is_platform_owner.is_(False),
    )

    normalized_search = (search or "").strip()
    if normalized_search:
        search_pattern = f"%{normalized_search}%"
        candidates_query = candidates_query.filter(
            (User.full_name.ilike(search_pattern))
            | (User.email.ilike(search_pattern))
        )

    total = candidates_query.count()
    candidates = (
        candidates_query
        .order_by(User.full_name.asc(), User.email.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    if not candidates:
        return {
            "candidates": [],
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    candidate_ids = [candidate.id for candidate in candidates]
    stats_rows = (
        db.query(
            Interview.user_id,
            func.count(func.distinct(Interview.id)),
            func.count(func.distinct(case(
                (Interview.status == InterviewStatus.COMPLETED.value, Interview.id),
            ))),
            func.avg(InterviewTurn.score),
        )
        .outerjoin(
            InterviewTurn,
            InterviewTurn.interview_id == Interview.id,
        )
        .filter(
            Interview.user_id.in_(candidate_ids),
            Interview.college_id == college_id,
        )
        .group_by(Interview.user_id)
        .all()
    )
    stats_by_candidate = {
        user_id: {
            "total_interviews": int(interview_count or 0),
            "completed_interviews": int(completed_count or 0),
            "average_score": (
                round(float(average_score), 2)
                if average_score is not None
                else None
            ),
        }
        for user_id, interview_count, completed_count, average_score in stats_rows
    }

    return {
        "candidates": [
            {
                "id": str(candidate.id),
                "full_name": candidate.full_name,
                "email": candidate.email,
                **stats_by_candidate.get(candidate.id, {
                    "total_interviews": 0,
                    "completed_interviews": 0,
                    "average_score": None,
                }),
            }
            for candidate in candidates
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


def get_admin_candidate_performance(
    db: Session,
    candidate_id,
    college_id: UUID,
    *,
    include_inactive: bool = False,
) -> dict | None:
    candidate_query = db.query(User).filter(
        User.id == candidate_id,
        User.is_admin.is_(False),
        User.is_faculty.is_(False),
        User.college_id == college_id,
        User.is_platform_owner.is_(False),
    )
    if not include_inactive:
        candidate_query = candidate_query.filter(User.is_active.is_(True))
    candidate = candidate_query.first()
    if candidate is None:
        return None

    interview_rows = (
        db.query(
            Interview,
            func.count(InterviewTurn.id),
            func.count(InterviewTurn.score),
            func.avg(InterviewTurn.score),
            func.max(InterviewTurn.evaluated_at),
        )
        .outerjoin(
            InterviewTurn,
            InterviewTurn.interview_id == Interview.id,
        )
        .filter(
            Interview.user_id == candidate.id,
            Interview.college_id == college_id,
        )
        .group_by(Interview.id)
        .order_by(
            func.max(InterviewTurn.evaluated_at).asc().nullsfirst(),
            Interview.id.asc(),
        )
        .all()
    )

    interviews = []
    scored_interviews = []
    total_evaluated_answers = 0
    overall_score_sum = 0.0
    completed_interviews = 0

    for interview, total_turns, evaluated_turns, average_score, last_evaluated_at in interview_rows:
        evaluated_count = int(evaluated_turns or 0)
        interview_average = (
            round(float(average_score), 2)
            if average_score is not None
            else None
        )
        if interview.status == InterviewStatus.COMPLETED.value:
            completed_interviews += 1
        if interview_average is not None:
            scored_interviews.append((interview, interview_average, last_evaluated_at))
            total_evaluated_answers += evaluated_count
            overall_score_sum += float(average_score) * evaluated_count

        interviews.append({
            "id": str(interview.id),
            "candidate_name": candidate.full_name,
            "role": interview.role,
            "status": interview.status,
            "current_stage": interview.current_stage,
            "faculty_user_id": (
                str(interview.faculty_user_id)
                if interview.faculty_user_id is not None
                else None
            ),
            "total_turns": int(total_turns or 0),
            "evaluated_turns": evaluated_count,
            "average_score": interview_average,
            "last_evaluated_at": last_evaluated_at,
        })

    overall_average = (
        round(overall_score_sum / total_evaluated_answers, 2)
        if total_evaluated_answers
        else None
    )
    growth_points = (
        round(scored_interviews[-1][1] - scored_interviews[0][1], 2)
        if len(scored_interviews) >= 2
        else None
    )

    stage_rows = (
        db.query(
            InterviewTurn.stage,
            func.avg(InterviewTurn.score),
            func.count(InterviewTurn.score),
        )
        .join(Interview, Interview.id == InterviewTurn.interview_id)
        .filter(
            Interview.user_id == candidate.id,
            Interview.college_id == college_id,
            InterviewTurn.score.isnot(None),
        )
        .group_by(InterviewTurn.stage)
        .order_by(func.avg(InterviewTurn.score).desc(), InterviewTurn.stage.asc())
        .all()
    )

    return {
        "candidate": {
            "id": str(candidate.id),
            "full_name": candidate.full_name,
            "email": candidate.email,
        },
        "total_interviews": len(interview_rows),
        "completed_interviews": completed_interviews,
        "evaluated_answers": total_evaluated_answers,
        "average_score": overall_average,
        "growth_points": growth_points,
        "interviews": interviews,
        "stage_performance": [
            {
                "stage": stage,
                "average_score": round(float(stage_average), 2),
                "evaluated_turns": int(stage_count),
            }
            for stage, stage_average, stage_count in stage_rows
        ],
    }
