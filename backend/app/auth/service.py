from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models.user import User
from app.models.college import College
from app.schemas.auth import UserRegister


class UserAlreadyExistsError(ValueError):
    pass


def get_or_create_default_college(db: Session) -> College:
    college = db.query(College).filter(College.slug == "aura-workspace").first()
    if college is None:
        college = College(name="AURA Workspace", slug="aura-workspace")
        db.add(college)
        db.flush()
    return college


def register_user(
    db: Session,
    data: UserRegister,
    *,
    college_id=None,
    section_id=None,
) -> User:
    email = str(data.email).strip().lower()

    existing_user = (
        db.query(User)
        .filter(User.email == email)
        .first()
    )

    if existing_user is not None:
        raise UserAlreadyExistsError(
            "An account with this email already exists"
        )

    college = get_or_create_default_college(db) if college_id is None else None
    user = User(
        full_name=data.full_name.strip(),
        email=email,
        password_hash=hash_password(data.password),
        college_id=college_id if college_id is not None else college.id,
        section_id=section_id,
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return user


def authenticate_user(
    db: Session,
    email: str,
    password: str,
) -> User | None:
    normalized_email = email.strip().lower()

    user = (
        db.query(User)
        .filter(User.email == normalized_email)
        .first()
    )

    if user is None or not user.is_active:
        return None

    if not verify_password(password, user.password_hash):
        return None

    return user
