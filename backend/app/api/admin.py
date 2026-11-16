from uuid import UUID
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import secrets

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import case, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.admin.service import (
    get_admin_candidate_performance,
    get_admin_dashboard,
    list_admin_candidates,
)
from app.auth.dependencies import require_admin, require_faculty
from app.core.database import get_db
from app.models.interview import Interview
from app.models.interview_turn import InterviewTurn
from app.models.user import User
from app.models.faculty_invitation import FacultyInvitation
from app.models.college_section import CollegeSection
from app.schemas.admin import (
    AdminCandidateListResponse,
    AdminCandidatePerformanceResponse,
    AdminUserListItem,
    AdminUserUpdate,
    AdminUserActiveUpdate,
    AdminDashboardResponse,
    FacultyListItem,
    FacultyInvitationCreate,
    FacultyInvitationCreated,
    FacultyInvitationListItem,
    InterviewFacultyAssignmentResponse,
    InterviewFacultyAssignmentUpdate,
)
from app.schemas.sections import (
    CollegeSectionCreate,
    CollegeSectionUpdate,
    CollegeSectionResponse,
    SectionStudentResponse,
    StudentSectionUpdate,
)


router = APIRouter(
    prefix="/admin",
    tags=["Administration"])
faculty_router = APIRouter(prefix="/faculty", tags=["Faculty"])


def _section_view(db: Session, section: CollegeSection) -> dict:
    mentor_name = None
    if section.mentor_user_id is not None:
        mentor_name = db.query(User.full_name).filter(
            User.id == section.mentor_user_id,
            User.college_id == section.college_id,
        ).scalar()
    student_count = (
        db.query(func.count(User.id))
        .filter(
            User.section_id == section.id,
            User.college_id == section.college_id,
            User.is_admin.is_(False),
            User.is_faculty.is_(False),
            User.is_platform_owner.is_(False),
        )
        .scalar()
        or 0
    )
    return {
        "id": str(section.id),
        "name": section.name,
        "mentor_user_id": str(section.mentor_user_id) if section.mentor_user_id else None,
        "mentor_name": mentor_name,
        "student_count": student_count,
    }


def _validate_section_mentor(
    db: Session,
    college_id,
    mentor_user_id: UUID | None,
) -> User | None:
    if mentor_user_id is None:
        return None
    mentor = (
        db.query(User)
        .filter(
            User.id == mentor_user_id,
            User.college_id == college_id,
            User.is_active.is_(True),
            User.is_faculty.is_(True),
            User.is_admin.is_(False),
            User.is_platform_owner.is_(False),
        )
        .first()
    )
    if mentor is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Choose an active faculty member from this college",
        )
    return mentor


def _section_students(db: Session, *, section_id: UUID, college_id: UUID) -> list[dict]:
    stats = (
        db.query(
            Interview.user_id.label("candidate_id"),
            func.count(func.distinct(Interview.id)).label("total_interviews"),
            func.count(
                func.distinct(
                    case(
                        (Interview.status == "COMPLETED", Interview.id),
                    )
                )
            ).label("completed_interviews"),
            func.avg(InterviewTurn.score).label("average_score"),
        )
        .outerjoin(InterviewTurn, InterviewTurn.interview_id == Interview.id)
        .filter(Interview.college_id == college_id)
        .group_by(Interview.user_id)
        .subquery()
    )
    students = (
        db.query(User, stats.c.total_interviews, stats.c.completed_interviews, stats.c.average_score)
        .outerjoin(stats, stats.c.candidate_id == User.id)
        .filter(
            User.section_id == section_id,
            User.college_id == college_id,
            User.is_admin.is_(False),
            User.is_faculty.is_(False),
            User.is_platform_owner.is_(False),
        )
        .order_by(User.full_name.asc(), User.email.asc())
        .all()
    )
    student_ids = [user.id for user, *_ in students]
    score_history: dict[UUID, list[float]] = {}
    if student_ids:
        score_rows = (
            db.query(
                Interview.user_id,
                func.avg(InterviewTurn.score),
                func.max(InterviewTurn.evaluated_at),
            )
            .join(InterviewTurn, InterviewTurn.interview_id == Interview.id)
            .filter(
                Interview.college_id == college_id,
                Interview.user_id.in_(student_ids),
                InterviewTurn.score.isnot(None),
            )
            .group_by(Interview.id, Interview.user_id)
            .order_by(func.max(InterviewTurn.evaluated_at).asc())
            .all()
        )
        for candidate_id, average, _ in score_rows:
            score_history.setdefault(candidate_id, []).append(float(average))
    return [
        {
            "id": str(user.id),
            "full_name": user.full_name,
            "email": user.email,
            "is_active": user.is_active,
            "total_interviews": int(total or 0),
            "completed_interviews": int(completed or 0),
            "average_score": round(float(average), 2) if average is not None else None,
            "growth_points": (
                round(score_history[user.id][-1] - score_history[user.id][0], 2)
                if len(score_history.get(user.id, [])) >= 2
                else None
            ),
        }
        for user, total, completed, average in students
    ]


@router.get("/dashboard",
    response_model=AdminDashboardResponse)
def get_admin_dashboard_endpoint(
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)):
    return get_admin_dashboard(db=db, college_id=admin_user.college_id)


@router.get("/candidates", response_model=AdminCandidateListResponse)
def list_admin_candidates_endpoint(
    search: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    return list_admin_candidates(
        db=db,
        college_id=admin_user.college_id,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/candidates/{candidate_id}/performance",
    response_model=AdminCandidatePerformanceResponse,
)
def get_admin_candidate_performance_endpoint(
    candidate_id: UUID,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    performance = get_admin_candidate_performance(
        db=db,
        candidate_id=candidate_id,
        college_id=admin_user.college_id,
    )
    if performance is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate not found",
        )
    return performance


@router.get("/faculty", response_model=list[FacultyListItem])
def list_faculty_users(
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    faculty_users = (
        db.query(User)
        .filter(
            User.is_faculty.is_(True),
            User.is_admin.is_(False),
            User.is_active.is_(True),
            User.college_id == admin_user.college_id,
            User.is_platform_owner.is_(False),
        )
        .order_by(User.full_name.asc())
        .all()
    )
    return [
        {
            "id": str(user.id),
            "full_name": user.full_name,
            "email": user.email,
        }
        for user in faculty_users
    ]


@router.get("/sections", response_model=list[CollegeSectionResponse])
def list_college_sections(
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    sections = (
        db.query(CollegeSection)
        .filter(CollegeSection.college_id == admin_user.college_id)
        .order_by(CollegeSection.name.asc())
        .all()
    )
    return [_section_view(db, section) for section in sections]


@router.post("/sections", response_model=CollegeSectionResponse, status_code=201)
def create_college_section(
    payload: CollegeSectionCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Section name cannot be blank")
    mentor = _validate_section_mentor(db, admin_user.college_id, payload.mentor_user_id)
    section = CollegeSection(
        college_id=admin_user.college_id,
        name=name,
        mentor_user_id=mentor.id if mentor else None,
    )
    db.add(section)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A section with this name already exists") from exc
    db.refresh(section)
    return _section_view(db, section)


@router.patch("/sections/{section_id}", response_model=CollegeSectionResponse)
def update_college_section(
    section_id: UUID,
    payload: CollegeSectionUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    section = (
        db.query(CollegeSection)
        .filter(
            CollegeSection.id == section_id,
            CollegeSection.college_id == admin_user.college_id,
        )
        .first()
    )
    if section is None:
        raise HTTPException(status_code=404, detail="Section not found")
    if not payload.model_fields_set:
        raise HTTPException(status_code=422, detail="Provide a section name or mentor")
    if "name" in payload.model_fields_set:
        name = (payload.name or "").strip()
        if not name:
            raise HTTPException(status_code=422, detail="Section name cannot be blank")
        section.name = name
    if "mentor_user_id" in payload.model_fields_set:
        mentor = _validate_section_mentor(
            db,
            admin_user.college_id,
            payload.mentor_user_id,
        )
        section.mentor_user_id = mentor.id if mentor else None
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A section with this name already exists") from exc
    db.refresh(section)
    return _section_view(db, section)


@router.delete("/sections/{section_id}", status_code=204)
def delete_empty_college_section(
    section_id: UUID,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    section = (
        db.query(CollegeSection)
        .filter(
            CollegeSection.id == section_id,
            CollegeSection.college_id == admin_user.college_id,
        )
        .first()
    )
    if section is None:
        raise HTTPException(status_code=404, detail="Section not found")
    member_count = db.query(func.count(User.id)).filter(User.section_id == section.id).scalar() or 0
    if member_count:
        raise HTTPException(
            status_code=409,
            detail="Move students out of this section before deleting it",
        )
    db.delete(section)
    db.commit()
    return Response(status_code=204)


@router.patch("/users/{user_id}/section", response_model=AdminUserListItem)
def assign_candidate_section(
    user_id: UUID,
    payload: StudentSectionUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    candidate = (
        db.query(User)
        .filter(User.id == user_id, User.college_id == admin_user.college_id)
        .first()
    )
    if candidate is None or candidate.is_admin or candidate.is_faculty or candidate.is_platform_owner:
        raise HTTPException(status_code=404, detail="Candidate not found")
    if payload.section_id is not None:
        section = (
            db.query(CollegeSection)
            .filter(
                CollegeSection.id == payload.section_id,
                CollegeSection.college_id == admin_user.college_id,
            )
            .first()
        )
        if section is None:
            raise HTTPException(status_code=404, detail="Section not found")
    candidate.section_id = payload.section_id
    db.commit()
    db.refresh(candidate)
    return {
        "id": str(candidate.id),
        "full_name": candidate.full_name,
        "email": candidate.email,
        "is_admin": candidate.is_admin,
        "is_faculty": candidate.is_faculty,
        "is_active": candidate.is_active,
        "section_id": str(candidate.section_id) if candidate.section_id else None,
    }


@router.get("/sections/{section_id}/students", response_model=list[SectionStudentResponse])
def list_admin_section_students(
    section_id: UUID,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    section = db.query(CollegeSection.id).filter(
        CollegeSection.id == section_id,
        CollegeSection.college_id == admin_user.college_id,
    ).first()
    if section is None:
        raise HTTPException(status_code=404, detail="Section not found")
    return _section_students(db, section_id=section_id, college_id=admin_user.college_id)


@faculty_router.get("/sections", response_model=list[CollegeSectionResponse])
def list_faculty_sections(
    db: Session = Depends(get_db),
    faculty_user: User = Depends(require_faculty),
):
    sections = (
        db.query(CollegeSection)
        .filter(
            CollegeSection.college_id == faculty_user.college_id,
            CollegeSection.mentor_user_id == faculty_user.id,
        )
        .order_by(CollegeSection.name.asc())
        .all()
    )
    return [_section_view(db, section) for section in sections]


@faculty_router.get("/sections/{section_id}/students", response_model=list[SectionStudentResponse])
def list_faculty_section_students(
    section_id: UUID,
    db: Session = Depends(get_db),
    faculty_user: User = Depends(require_faculty),
):
    section = db.query(CollegeSection.id).filter(
        CollegeSection.id == section_id,
        CollegeSection.college_id == faculty_user.college_id,
        CollegeSection.mentor_user_id == faculty_user.id,
    ).first()
    if section is None:
        raise HTTPException(status_code=404, detail="Section not found")
    return _section_students(db, section_id=section_id, college_id=faculty_user.college_id)


@faculty_router.get(
    "/sections/{section_id}/students/{candidate_id}/performance",
    response_model=AdminCandidatePerformanceResponse,
)
def get_faculty_section_student_performance(
    section_id: UUID,
    candidate_id: UUID,
    db: Session = Depends(get_db),
    faculty_user: User = Depends(require_faculty),
):
    section = db.query(CollegeSection.id).filter(
        CollegeSection.id == section_id,
        CollegeSection.college_id == faculty_user.college_id,
        CollegeSection.mentor_user_id == faculty_user.id,
    ).first()
    if section is None:
        raise HTTPException(status_code=404, detail="Section not found")

    student = db.query(User.id).filter(
        User.id == candidate_id,
        User.section_id == section_id,
        User.college_id == faculty_user.college_id,
        User.is_admin.is_(False),
        User.is_faculty.is_(False),
        User.is_platform_owner.is_(False),
    ).first()
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found")

    performance = get_admin_candidate_performance(
        db=db,
        candidate_id=candidate_id,
        college_id=faculty_user.college_id,
        include_inactive=True,
    )
    if performance is None:
        raise HTTPException(status_code=404, detail="Student not found")
    return performance


@router.get("/users", response_model=list[AdminUserListItem])
def list_active_users_for_admin(
    include_inactive: bool = Query(default=False),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    users_query = db.query(User)
    users_query = users_query.filter(
        User.college_id == admin_user.college_id,
        User.is_platform_owner.is_(False),
    )
    if not include_inactive:
        users_query = users_query.filter(User.is_active.is_(True))
    users = users_query.order_by(User.full_name.asc()).all()
    return [
        {
            "id": str(user.id),
            "full_name": user.full_name,
            "email": user.email,
            "is_admin": user.is_admin,
            "is_faculty": user.is_faculty,
            "is_active": user.is_active,
            "section_id": str(user.section_id) if user.section_id else None,
        }
        for user in users
    ]


@router.patch("/users/{user_id}", response_model=AdminUserListItem)
def update_user_details(
    user_id: UUID,
    payload: AdminUserUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    user = (
        db.query(User)
        .filter(
            User.id == user_id,
            User.college_id == admin_user.college_id,
        )
        .first()
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    if user.is_admin or user.is_platform_owner:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Administrator account details cannot be changed here",
        )
    if not payload.model_fields_set:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide a name or email to update",
        )
    if (
        ("full_name" in payload.model_fields_set and payload.full_name is None)
        or ("email" in payload.model_fields_set and payload.email is None)
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Name and email cannot be blank",
        )

    if payload.full_name is not None:
        full_name = payload.full_name.strip()
        if not full_name:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Name cannot be blank",
            )
        user.full_name = full_name

    if payload.email is not None:
        email = str(payload.email).strip().lower()
        existing = db.query(User).filter(User.email == email, User.id != user.id).first()
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists",
            )
        user.email = email

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        ) from exc
    db.refresh(user)
    return {
        "id": str(user.id),
        "full_name": user.full_name,
        "email": user.email,
        "is_admin": user.is_admin,
        "is_faculty": user.is_faculty,
        "is_active": user.is_active,
        "section_id": str(user.section_id) if user.section_id else None,
    }


@router.patch("/users/{user_id}/active", response_model=AdminUserListItem)
def update_user_active_status(
    user_id: UUID,
    payload: AdminUserActiveUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    user = (
        db.query(User)
        .filter(
            User.id == user_id,
            User.college_id == admin_user.college_id,
        )
        .first()
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    if user.is_admin or user.is_platform_owner:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Administrator accounts cannot be deactivated here",
        )

    if user.is_active and not payload.is_active:
        db.query(Interview).filter(
            Interview.faculty_user_id == user.id,
            Interview.college_id == admin_user.college_id,
        ).update(
            {Interview.faculty_user_id: None},
            synchronize_session=False,
        )

    user.is_active = payload.is_active
    db.commit()
    db.refresh(user)
    return {
        "id": str(user.id),
        "full_name": user.full_name,
        "email": user.email,
        "is_admin": user.is_admin,
        "is_faculty": user.is_faculty,
        "is_active": user.is_active,
        "section_id": str(user.section_id) if user.section_id else None,
    }


def _invitation_status(invitation: FacultyInvitation, now: datetime) -> str:
    if invitation.accepted_at is not None:
        return "ACCEPTED"
    if invitation.revoked_at is not None:
        return "REVOKED"
    expires_at = invitation.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return "EXPIRED" if expires_at <= now else "PENDING"


@router.post(
    "/faculty-invitations",
    response_model=FacultyInvitationCreated,
    status_code=status.HTTP_201_CREATED,
)
def create_faculty_invitation(
    payload: FacultyInvitationCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    full_name = payload.full_name.strip()
    if not full_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Faculty name cannot be blank",
        )
    email = str(payload.email).strip().lower()
    existing_user = (
        db.query(User.id)
        .filter(func.lower(User.email) == email)
        .first()
    )
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    now = datetime.now(timezone.utc)
    pending = (
        db.query(FacultyInvitation)
        .filter(
            FacultyInvitation.college_id == admin_user.college_id,
            func.lower(FacultyInvitation.email) == email,
            FacultyInvitation.accepted_at.is_(None),
            FacultyInvitation.revoked_at.is_(None),
        )
        .first()
    )
    if pending is not None and _invitation_status(pending, now) == "PENDING":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A pending invitation already exists for this email",
        )

    invitation_code = secrets.token_urlsafe(36)
    invitation = FacultyInvitation(
        college_id=admin_user.college_id,
        full_name=full_name,
        email=email,
        token_hash=sha256(invitation_code.encode("utf-8")).hexdigest(),
        expires_at=now + timedelta(days=7),
        created_by_user_id=admin_user.id,
    )
    db.add(invitation)
    db.commit()
    db.refresh(invitation)
    return {
        "id": str(invitation.id),
        "full_name": invitation.full_name,
        "email": invitation.email,
        "expires_at": invitation.expires_at,
        "invitation_code": invitation_code,
    }


@router.get(
    "/faculty-invitations",
    response_model=list[FacultyInvitationListItem],
)
def list_faculty_invitations(
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    now = datetime.now(timezone.utc)
    invitations = (
        db.query(FacultyInvitation)
        .filter(FacultyInvitation.college_id == admin_user.college_id)
        .order_by(FacultyInvitation.created_at.desc())
        .all()
    )
    return [
        {
            "id": str(item.id),
            "full_name": item.full_name,
            "email": item.email,
            "status": _invitation_status(item, now),
            "expires_at": item.expires_at,
            "created_at": item.created_at,
        }
        for item in invitations
    ]


@router.post(
    "/faculty-invitations/{invitation_id}/revoke",
    response_model=FacultyInvitationListItem,
)
def revoke_faculty_invitation(
    invitation_id: UUID,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    invitation = (
        db.query(FacultyInvitation)
        .filter(
            FacultyInvitation.id == invitation_id,
            FacultyInvitation.college_id == admin_user.college_id,
        )
        .first()
    )
    if invitation is None:
        raise HTTPException(status_code=404, detail="Invitation not found")
    if _invitation_status(invitation, datetime.now(timezone.utc)) != "PENDING":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only a pending invitation can be revoked",
        )
    invitation.revoked_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(invitation)
    return {
        "id": str(invitation.id),
        "full_name": invitation.full_name,
        "email": invitation.email,
        "status": "REVOKED",
        "expires_at": invitation.expires_at,
        "created_at": invitation.created_at,
    }


@router.patch(
    "/interviews/{interview_id}/faculty",
    response_model=InterviewFacultyAssignmentResponse,
)
def assign_interview_to_faculty(
    interview_id: UUID,
    payload: InterviewFacultyAssignmentUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    interview = (
        db.query(Interview)
        .filter(
            Interview.id == interview_id,
            Interview.college_id == admin_user.college_id,
        )
        .first()
    )
    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found",
        )

    faculty_user = None
    if payload.faculty_user_id is not None:
        faculty_user = (
            db.query(User)
            .filter(
                User.id == payload.faculty_user_id,
                User.college_id == admin_user.college_id,
            )
            .first()
        )
        if faculty_user is None or not faculty_user.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Faculty user not found",
            )
        if faculty_user.is_admin or not faculty_user.is_faculty:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The selected user does not have faculty access",
            )

    interview.faculty_user_id = (
        faculty_user.id if faculty_user is not None else None
    )
    db.commit()
    db.refresh(interview)

    return {
        "interview_id": str(interview.id),
        "faculty_user_id": (
            str(interview.faculty_user_id)
            if interview.faculty_user_id is not None
            else None
        ),
    }
