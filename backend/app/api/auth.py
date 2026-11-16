from hashlib import sha256
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.auth.dependencies import get_current_user, require_platform_owner
from app.college_access import get_college_license_status
from app.models.user import User
from app.models.college import College
from app.models.college_license import CollegeLicense
from app.models.faculty_invitation import FacultyInvitation
from app.models.college_section import CollegeSection

from app.auth.service import (UserAlreadyExistsError,authenticate_user,register_user)
from app.core.database import get_db
from app.core.security import create_access_token, hash_password, verify_password
from app.core.rate_limit import limiter
from app.schemas.auth import (
    AuthTokenResponse,
    CollegeAccountActivationRequest,
    CollegeAccountActivationResponse,
    CollegeActivationRequest,
    CollegeActivationPreviewResponse,
    CurrentUserResponse,
    UserLogin,
    UserRegister,
    OwnerCredentialUpdate,
    FacultyInvitationAcceptRequest,
    FacultyInvitationAcceptResponse,
    OwnerRecoveryResetRequest,
    OwnerRecoveryResetResponse,
    CandidateInstitutionSectionsResponse,
)


router = APIRouter(prefix="/auth",tags=["Authentication"])


def _get_activatable_college_license(db: Session, license_key: str):
    key_hash = sha256(license_key.strip().encode("utf-8")).hexdigest()
    license_record = (
        db.query(CollegeLicense)
        .filter(CollegeLicense.key_hash == key_hash)
        .with_for_update()
        .first()
    )
    if license_record is None or license_record.claimed_at is not None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="This college activation key is invalid or already used",
        )

    college = db.get(College, license_record.college_id)
    license_status, current_license = (
        get_college_license_status(db, college)
        if college is not None
        else ("UNLICENSED", None)
    )
    if (
        college is None
        or college.is_legacy
        or college.is_suspended
        or license_status != "ACTIVE"
        or current_license is None
        or current_license.id != license_record.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This college license is not active",
        )
    return college, license_record


@router.post(
    "/college-activation/preview",
    response_model=CollegeActivationPreviewResponse,
)
@limiter.limit("10/minute")
def preview_college_activation(
    request: Request,
    payload: CollegeActivationRequest,
    db: Session = Depends(get_db),
):
    college, _ = _get_activatable_college_license(db, payload.license_key)
    return {"college_name": college.name}


@router.post(
    "/activate-college-account",
    response_model=CollegeAccountActivationResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("5/hour")
def activate_college_account(
    request: Request,
    payload: CollegeAccountActivationRequest,
    db: Session = Depends(get_db),
):
    email = str(payload.email).strip().lower()
    existing_user = (
        db.query(User.id)
        .filter(func.lower(User.email) == email)
        .first()
    )
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists. Sign in or use the assigned college admin email.",
        )

    college, license_record = _get_activatable_college_license(
        db,
        payload.license_key,
    )
    if (
        not college.admin_email
        or email != college.admin_email.strip().lower()
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This activation key is assigned to a different admin email",
        )

    user = User(
        college_id=college.id,
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        is_admin=True,
        is_faculty=False,
        is_platform_owner=False,
    )
    college_name = college.name
    db.add(user)
    try:
        db.flush()
        license_record.claimed_at = datetime.now(timezone.utc)
        license_record.activated_by_user_id = user.id
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This activation key or admin account has already been used",
        ) from exc

    return {"college_name": college_name, "email": email}


@router.post(
    "/accept-faculty-invitation",
    response_model=FacultyInvitationAcceptResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("10/hour")
def accept_faculty_invitation(
    request: Request,
    payload: FacultyInvitationAcceptRequest,
    db: Session = Depends(get_db),
):
    token_hash = sha256(payload.invitation_code.strip().encode("utf-8")).hexdigest()
    invitation = (
        db.query(FacultyInvitation)
        .filter(FacultyInvitation.token_hash == token_hash)
        .with_for_update()
        .first()
    )
    now = datetime.now(timezone.utc)
    expires_at = invitation.expires_at if invitation is not None else None
    if expires_at is not None and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if (
        invitation is None
        or invitation.accepted_at is not None
        or invitation.revoked_at is not None
        or expires_at is None
        or expires_at <= now
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="This faculty invitation is invalid, expired, or already used",
        )

    email = invitation.email.strip().lower()
    if db.query(User.id).filter(func.lower(User.email) == email).first() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists. Sign in or contact your college administrator.",
        )

    college = db.get(College, invitation.college_id)
    license_status, _ = (
        get_college_license_status(db, college)
        if college is not None
        else ("UNLICENSED", None)
    )
    if college is None or college.is_suspended or license_status not in {"LEGACY", "ACTIVE"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This college workspace is not active",
        )

    user = User(
        college_id=college.id,
        email=email,
        password_hash=hash_password(payload.password),
        full_name=invitation.full_name,
        is_admin=False,
        is_faculty=True,
        is_platform_owner=False,
    )
    college_name = college.name
    db.add(user)
    try:
        db.flush()
        invitation.accepted_at = now
        invitation.accepted_user_id = user.id
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This invitation has already been used or the account already exists",
        ) from exc
    return {"college_name": college_name, "email": email}


@router.post("/register",response_model=CurrentUserResponse,status_code=status.HTTP_201_CREATED)
@limiter.limit("5/hour")
def register_endpoint(
    request: Request,
    payload: UserRegister,
    db: Session = Depends(get_db),
):
    college_id = None
    section_id = None
    if payload.workspace_id is not None or payload.section_id is not None:
        if not payload.workspace_id or payload.section_id is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Choose an institution and one of its sections",
            )

        college = db.query(College).filter(
            College.slug == payload.workspace_id.strip().lower(),
        ).first()
        if college is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Institution or section was not found",
            )
        license_status, _ = get_college_license_status(db, college)
        if college.is_legacy or license_status != "ACTIVE":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Institution or section was not found",
            )

        section = db.query(CollegeSection.id).filter(
            CollegeSection.id == payload.section_id,
            CollegeSection.college_id == college.id,
        ).first()
        if section is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Institution or section was not found",
            )
        college_id = college.id
        section_id = section.id

    try:
        return register_user(
            db=db,
            data=payload,
            college_id=college_id,
            section_id=section_id,
        )
    except UserAlreadyExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,detail=str(exc))


@router.get(
    "/institutions/{workspace_id}/sections",
    response_model=CandidateInstitutionSectionsResponse,
)
def list_candidate_institution_sections(
    workspace_id: str,
    db: Session = Depends(get_db),
):
    college = db.query(College).filter(
        College.slug == workspace_id.strip().lower(),
    ).first()
    if college is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Institution or section was not found",
        )

    license_status, _ = get_college_license_status(db, college)
    if college.is_legacy or license_status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Institution or section was not found",
        )

    sections = (
        db.query(
            CollegeSection.id,
            CollegeSection.name,
            User.full_name.label("mentor_name"),
        )
        .outerjoin(
            User,
            (User.id == CollegeSection.mentor_user_id)
            & User.is_active.is_(True)
            & User.is_faculty.is_(True)
            & User.is_admin.is_(False)
            & User.is_platform_owner.is_(False),
        )
        .filter(CollegeSection.college_id == college.id)
        .order_by(CollegeSection.name.asc())
        .all()
    )
    return {
        "workspace_id": college.slug,
        "college_name": college.name,
        "sections": [
            {"id": row.id, "name": row.name, "mentor_name": row.mentor_name}
            for row in sections
        ],
    }


@router.post("/login",response_model=AuthTokenResponse)
@limiter.limit("15/minute")
def login_endpoint(
    request: Request,
    payload: UserLogin,
    db: Session = Depends(get_db),
):

    user = authenticate_user(
        db=db,
        email=str(payload.email),
        password=payload.password)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"})

    if not user.is_platform_owner:
        college = db.get(College, user.college_id)
        license_status, _ = (
            get_college_license_status(db, college)
            if college is not None
            else ("UNLICENSED", None)
        )
        if license_status not in {"LEGACY", "ACTIVE"}:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="College access has expired or is suspended",
            )

    return {
        "access_token": create_access_token(str(user.id)),
        "token_type": "bearer"}


@router.post(
    "/owner/recovery/reset",
    response_model=OwnerRecoveryResetResponse,
)
@limiter.limit("5/minute")
def reset_owner_password_with_recovery_code(
    request: Request,
    payload: OwnerRecoveryResetRequest,
    db: Session = Depends(get_db),
):
    normalized_email = str(payload.email).strip().lower()
    owner = (
        db.query(User)
        .filter(
            func.lower(User.email) == normalized_email,
            User.is_platform_owner.is_(True),
        )
        .with_for_update()
        .first()
    )
    generic_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Owner email or recovery code is incorrect",
    )
    if owner is None or owner.owner_recovery_key_hash is None:
        raise generic_error

    now = datetime.now(timezone.utc)
    locked_until = owner.owner_recovery_locked_until
    if locked_until is not None:
        if locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=timezone.utc)
        if locked_until > now:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Owner recovery is temporarily locked. Try again later.",
            )

    if not verify_password(payload.recovery_code.strip(), owner.owner_recovery_key_hash):
        owner.owner_recovery_failed_attempts += 1
        if owner.owner_recovery_failed_attempts >= 5:
            owner.owner_recovery_failed_attempts = 0
            owner.owner_recovery_locked_until = now + timedelta(minutes=15)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many incorrect recovery attempts. Try again in 15 minutes.",
            )
        db.commit()
        raise generic_error

    owner.password_hash = hash_password(payload.new_password)
    owner.owner_recovery_failed_attempts = 0
    owner.owner_recovery_locked_until = None
    db.commit()
    return {"message": "Owner password reset successfully. Sign in with the new password."}


@router.post("/activate-college", response_model=CurrentUserResponse)
def activate_college_admin(
    payload: CollegeActivationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    current_college = db.get(College, current_user.college_id)
    if (
        current_user.is_platform_owner
        or current_user.is_admin
        or current_user.is_faculty
        or current_college is None
        or not current_college.is_legacy
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only an unassigned account can activate a college",
        )

    key_hash = sha256(payload.license_key.strip().encode("utf-8")).hexdigest()
    license_record = (
        db.query(CollegeLicense)
        .filter(CollegeLicense.key_hash == key_hash)
        .with_for_update()
        .first()
    )
    if license_record is None or license_record.claimed_at is not None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="This college activation key is invalid or already used",
        )

    college = db.get(College, license_record.college_id)
    license_status, current_license = (
        get_college_license_status(db, college)
        if college is not None
        else ("UNLICENSED", None)
    )
    if (
        college is None
        or college.is_legacy
        or college.is_suspended
        or license_status != "ACTIVE"
        or current_license is None
        or current_license.id != license_record.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This college license is not active",
        )

    if (
        not college.admin_email
        or current_user.email.strip().lower() != college.admin_email.strip().lower()
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This activation key is assigned to a different admin email",
        )

    current_user.college_id = college.id
    current_user.is_admin = True
    current_user.is_faculty = False
    license_record.claimed_at = datetime.now(timezone.utc)
    license_record.activated_by_user_id = current_user.id
    db.commit()
    db.refresh(current_user)
    return current_user

@router.get("/me",response_model=CurrentUserResponse)
def get_current_user_endpoint(
    current_user: User = Depends(get_current_user)):
    return current_user


@router.patch("/me/credentials", response_model=CurrentUserResponse)
def update_platform_owner_credentials(
    payload: OwnerCredentialUpdate,
    owner: User = Depends(require_platform_owner),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, owner.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Current password is incorrect",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if payload.new_email is None and payload.new_password is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Enter a new email, a new password, or both",
        )

    if payload.new_email is not None:
        normalized_email = str(payload.new_email).strip().lower()
        existing_user = (
            db.query(User.id)
            .filter(
                func.lower(User.email) == normalized_email,
                User.id != owner.id,
            )
            .first()
        )
        if existing_user is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists",
            )
        owner.email = normalized_email

    if payload.new_password is not None:
        owner.password_hash = hash_password(payload.new_password)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not update the owner sign-in details",
        ) from exc

    db.refresh(owner)
    return owner
