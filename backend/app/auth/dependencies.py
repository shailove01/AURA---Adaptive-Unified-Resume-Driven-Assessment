from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)
from sqlalchemy.orm import Session

from app.college_access import college_access_is_active
from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.user import User
from app.models.interview import Interview
from app.models.college import College
from app.models.college_section import CollegeSection


bearer_scheme = HTTPBearer(auto_error=False)


def _faculty_mentors_interview(db: Session, interview: Interview, faculty: User) -> bool:
    if interview.user_id is None:
        return False
    return (
        db.query(CollegeSection.id)
        .join(User, User.section_id == CollegeSection.id)
        .filter(
            User.id == interview.user_id,
            User.college_id == faculty.college_id,
            CollegeSection.college_id == faculty.college_id,
            CollegeSection.mentor_user_id == faculty.id,
        )
        .first()
        is not None
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db)) -> User:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"})

    try:
        user_id = UUID(decode_access_token(credentials.credentials))

    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"})

    user = db.get(User, user_id)

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is unavailable",
            headers={"WWW-Authenticate": "Bearer"})

    if not user.is_platform_owner:
        college = db.get(College, user.college_id)
        if college is None or not college_access_is_active(db, college):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="College access has expired or is suspended",
            )

    return user


def require_admin(
    current_user: User = Depends(get_current_user)) -> User:
    if not current_user.is_admin or current_user.is_platform_owner:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator access required")
    return current_user


def require_platform_owner(
    current_user: User = Depends(get_current_user),
) -> User:
    if not current_user.is_platform_owner:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform owner access required",
        )
    return current_user


def require_faculty(
    current_user: User = Depends(get_current_user),
) -> User:
    if not current_user.is_faculty or current_user.is_platform_owner:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Faculty access required",
        )
    return current_user


def require_staff(
    current_user: User = Depends(get_current_user),
) -> User:
    if (
        current_user.is_platform_owner
        or (not current_user.is_admin and not current_user.is_faculty)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Faculty or administrator access required",
        )
    return current_user


def get_report_interview(
    interview_id: UUID,
    current_user: User = Depends(require_staff),
    db: Session = Depends(get_db),
) -> Interview:
    interview = db.get(Interview, interview_id)

    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found",
        )

    if interview.college_id != current_user.college_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found",
        )

    if not current_user.is_admin and (
        interview.faculty_user_id != current_user.id
        and not _faculty_mentors_interview(db, interview, current_user)
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found",
        )

    return interview


def get_accessible_interview(
    interview_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Interview:
    interview = db.get(Interview, interview_id)

    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found",
        )

    if interview.college_id != current_user.college_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found",
        )

    is_owner = (
        not current_user.is_platform_owner
        and interview.user_id == current_user.id
    )
    is_assigned_staff = (
        (current_user.is_admin and not current_user.is_platform_owner)
        or (
            current_user.is_faculty
            and (
                interview.faculty_user_id == current_user.id
                or _faculty_mentors_interview(db, interview, current_user)
            )
        )
    )

    if not is_owner and not is_assigned_staff:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found",
        )

    return interview




def get_owned_interview(interview_id : UUID,
                        current_user:User = Depends(get_current_user),
                        db: Session = Depends(get_db)) -> Interview :
    interview = db.get(Interview, interview_id)
    if (
        interview is None
        or current_user.is_platform_owner
        or interview.college_id != current_user.college_id
        or interview.user_id != current_user.id
    ):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                            detail = "Interview not found")
    return interview
