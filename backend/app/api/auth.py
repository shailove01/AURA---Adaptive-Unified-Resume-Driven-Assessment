from hashlib import sha256
import hmac
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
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
from app.models.registration_otp import RegistrationOtp
from app.models.password_reset_otp import PasswordResetOtp

from app.auth.service import (UserAlreadyExistsError,authenticate_user,register_user)
from app.auth.email import send_registration_otp, send_password_reset_otp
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
    RegistrationOtpResponse,
    RegistrationOtpVerifyRequest,
    CandidatePasswordResetRequest,
    CandidatePasswordResetConfirm,
)


router = APIRouter(prefix="/auth",tags=["Authentication"])
logger = logging.getLogger(__name__)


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


def _registration_otp_is_required() -> bool:
    is_production = (
        os.getenv("AURA_ENVIRONMENT", "").strip().lower() == "production"
        or os.getenv("VERCEL") == "1"
        or os.getenv("RENDER", "").strip().lower() == "true"
    )
    return is_production or os.getenv("EMAIL_OTP_REQUIRED", "false").strip().lower() in {
        "1", "true", "yes", "on"
    }


def _registration_otp_digest(email: str, code: str) -> str:
    secret = os.getenv("JWT_SECRET_KEY", "")
    if not secret:
        raise RuntimeError("JWT_SECRET_KEY is not configured")
    message = f"aura-registration-otp:{email}:{code}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), message, "sha256").hexdigest()


def _password_reset_otp_digest(email: str, code: str) -> str:
    secret = os.getenv("JWT_SECRET_KEY", "")
    if not secret:
        raise RuntimeError("JWT_SECRET_KEY is not configured")
    message = f"aura-candidate-password-reset:{email}:{code}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), message, "sha256").hexdigest()


def _password_reset_response() -> dict:
    return {
        "message": "If an active candidate account exists for this email, a reset code has been sent. It is valid for 10 minutes.",
        "expires_in_seconds": 600,
    }


@router.post("/password-reset/request", status_code=status.HTTP_202_ACCEPTED)
@limiter.limit("5/hour")
def request_candidate_password_reset(
    request: Request,
    payload: CandidatePasswordResetRequest,
    db: Session = Depends(get_db),
):
    email = str(payload.email).strip().lower()
    generic_response = _password_reset_response()
    candidate = (
        db.query(User)
        .filter(func.lower(User.email) == email)
        .first()
    )
    if (
        candidate is None
        or not candidate.is_active
        or candidate.is_admin
        or candidate.is_faculty
        or candidate.is_platform_owner
    ):
        return generic_response

    now = datetime.now(timezone.utc)
    db.query(PasswordResetOtp).filter(
        PasswordResetOtp.expires_at < now,
        PasswordResetOtp.send_window_started_at < now - timedelta(hours=1),
    ).delete(synchronize_session=False)
    challenge = (
        db.query(PasswordResetOtp)
        .filter(PasswordResetOtp.email == email)
        .with_for_update()
        .first()
    )
    if challenge is not None:
        window_started_at = challenge.send_window_started_at
        if window_started_at.tzinfo is None:
            window_started_at = window_started_at.replace(tzinfo=timezone.utc)
        if now - window_started_at >= timedelta(hours=1):
            challenge.send_window_started_at = now
            challenge.send_count = 0
        if challenge.send_count >= 5:
            return generic_response
    else:
        challenge = PasswordResetOtp(
            email=email,
            otp_digest="pending",
            expires_at=now,
            sent_at=now,
            send_window_started_at=now,
            send_count=0,
            failed_attempts=0,
        )
        db.add(challenge)

    code = f"{secrets.randbelow(1_000_000):06d}"
    challenge.otp_digest = _password_reset_otp_digest(email, code)
    challenge.expires_at = now + timedelta(minutes=10)
    challenge.sent_at = now
    challenge.send_count += 1
    challenge.failed_attempts = 0
    stage = "database_prepare"
    try:
        db.flush()
        stage = "email_send"
        send_password_reset_otp(email, code)
        stage = "database_commit"
        db.commit()
    except Exception as exc:
        smtp_code = getattr(exc, "smtp_code", None)
        http_status = getattr(exc, "code", None)
        error_number = getattr(exc, "errno", None)
        logger.error(
            "Candidate password reset delivery failed "
            "(stage=%s, error_type=%s, smtp_code=%s, http_status=%s, errno=%s)",
            stage,
            type(exc).__name__,
            smtp_code if isinstance(smtp_code, (int, str)) else None,
            http_status if isinstance(http_status, int) else None,
            error_number if isinstance(error_number, int) else None,
        )
        db.rollback()
        # Keep the same response for every submitted email to avoid account discovery.
        return generic_response

    return generic_response


@router.post("/password-reset/confirm")
@limiter.limit("10/hour")
def confirm_candidate_password_reset(
    request: Request,
    payload: CandidatePasswordResetConfirm,
    db: Session = Depends(get_db),
):
    email = str(payload.email).strip().lower()
    invalid_code = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="The reset code is invalid or expired.",
    )
    challenge = (
        db.query(PasswordResetOtp)
        .filter(PasswordResetOtp.email == email)
        .with_for_update()
        .first()
    )
    if challenge is None:
        raise invalid_code

    now = datetime.now(timezone.utc)
    expires_at = challenge.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        db.delete(challenge)
        db.commit()
        raise invalid_code
    if challenge.failed_attempts >= 5:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many incorrect codes. Request a new code and try again.",
        )

    submitted_digest = _password_reset_otp_digest(email, payload.code)
    if not hmac.compare_digest(submitted_digest, challenge.otp_digest):
        challenge.failed_attempts += 1
        db.commit()
        if challenge.failed_attempts >= 5:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many incorrect codes. Request a new code and try again.",
            )
        raise invalid_code

    candidate = (
        db.query(User)
        .filter(func.lower(User.email) == email)
        .with_for_update()
        .first()
    )
    if (
        candidate is None
        or not candidate.is_active
        or candidate.is_admin
        or candidate.is_faculty
        or candidate.is_platform_owner
    ):
        db.delete(challenge)
        db.commit()
        raise invalid_code

    candidate.password_hash = hash_password(payload.new_password)
    db.delete(challenge)
    db.commit()
    return {"message": "Candidate password reset successfully. You can now sign in."}


def _registration_otp_response() -> dict:
    return {
        "message": "If this email is eligible for signup, a verification code has been sent. "
        "It is valid for 10 minutes. Existing accounts can sign in instead.",
        "verification_required": True,
        "expires_in_seconds": 600,
    }


@router.post(
    "/register",
    response_model=CurrentUserResponse | RegistrationOtpResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
@limiter.limit("5/hour")
def register_endpoint(
    request: Request,
    payload: UserRegister,
    response: Response,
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
        if _registration_otp_is_required():
            return _start_candidate_registration_verification(
                db=db,
                payload=payload,
                college_id=college_id,
                section_id=section_id,
            )
        user = register_user(
            db=db,
            data=payload,
            college_id=college_id,
            section_id=section_id,
        )
        response.status_code = status.HTTP_201_CREATED
        return user
    except UserAlreadyExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,detail=str(exc))


def _start_candidate_registration_verification(
    *,
    db: Session,
    payload: UserRegister,
    college_id,
    section_id,
) -> dict:
    email = str(payload.email).strip().lower()
    now = datetime.now(timezone.utc)
    password_hash = hash_password(payload.password)

    # Opportunistically clean stale challenges so abandoned signup attempts
    # do not accumulate indefinitely.
    db.query(RegistrationOtp).filter(
        RegistrationOtp.expires_at < now,
        RegistrationOtp.send_window_started_at < now - timedelta(hours=1),
    ).delete(synchronize_session=False)

    # Keep the start response generic so it cannot be used to enumerate accounts.
    if db.query(User.id).filter(func.lower(User.email) == email).first() is not None:
        return _registration_otp_response()

    challenge = (
        db.query(RegistrationOtp)
        .filter(RegistrationOtp.email == email)
        .with_for_update()
        .first()
    )
    if challenge is not None:
        window_started_at = challenge.send_window_started_at
        if window_started_at.tzinfo is None:
            window_started_at = window_started_at.replace(tzinfo=timezone.utc)
        if now - window_started_at >= timedelta(hours=1):
            challenge.send_window_started_at = now
            challenge.send_count = 0
        if challenge.send_count >= 5:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many verification emails were requested. Try again later.",
            )
    else:
        challenge = RegistrationOtp(
            email=email,
            full_name=payload.full_name.strip(),
            password_hash=password_hash,
            college_id=college_id,
            section_id=section_id,
            otp_digest="pending",
            expires_at=now,
            sent_at=now,
            send_window_started_at=now,
            send_count=0,
            failed_attempts=0,
        )
        db.add(challenge)

    code = f"{secrets.randbelow(1_000_000):06d}"
    challenge.full_name = payload.full_name.strip()
    challenge.password_hash = password_hash
    challenge.college_id = college_id
    challenge.section_id = section_id
    challenge.otp_digest = _registration_otp_digest(email, code)
    challenge.expires_at = now + timedelta(minutes=10)
    challenge.sent_at = now
    challenge.send_count += 1
    challenge.failed_attempts = 0

    stage = "database_prepare"
    try:
        db.flush()
        stage = "email_send"
        send_registration_otp(email, code)
        stage = "database_commit"
        db.commit()
    except Exception as exc:
        # Log only safe diagnostic metadata. Provider exception messages can
        # include recipient details or other sensitive values.
        smtp_code = getattr(exc, "smtp_code", None)
        http_status = getattr(exc, "code", None)
        error_number = getattr(exc, "errno", None)
        logger.error(
            "Candidate registration verification failed "
            "(stage=%s, error_type=%s, smtp_code=%s, http_status=%s, errno=%s)",
            stage,
            type(exc).__name__,
            smtp_code if isinstance(smtp_code, (int, str)) else None,
            http_status if isinstance(http_status, int) else None,
            error_number if isinstance(error_number, int) else None,
        )
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Email verification is temporarily unavailable. Please try again later.",
        ) from exc

    return _registration_otp_response()


@router.post(
    "/register/verify",
    response_model=CurrentUserResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("10/hour")
def verify_candidate_registration_otp(
    request: Request,
    payload: RegistrationOtpVerifyRequest,
    db: Session = Depends(get_db),
):
    email = str(payload.email).strip().lower()
    challenge = (
        db.query(RegistrationOtp)
        .filter(RegistrationOtp.email == email)
        .with_for_update()
        .first()
    )
    invalid_code = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="The verification code is invalid or expired.",
    )
    if challenge is None:
        raise invalid_code

    now = datetime.now(timezone.utc)
    expires_at = challenge.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        db.delete(challenge)
        db.commit()
        raise invalid_code

    if challenge.failed_attempts >= 5:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many incorrect codes. Request a new code and try again.",
        )

    expected_digest = challenge.otp_digest
    submitted_digest = _registration_otp_digest(email, payload.code)
    if not hmac.compare_digest(submitted_digest, expected_digest):
        challenge.failed_attempts += 1
        db.commit()
        if challenge.failed_attempts >= 5:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many incorrect codes. Request a new code and try again.",
            )
        raise invalid_code

    if db.query(User.id).filter(func.lower(User.email) == email).first() is not None:
        db.delete(challenge)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists. Sign in instead.",
        )

    college = None
    if challenge.college_id is not None:
        college = db.get(College, challenge.college_id)
        license_status, _ = (
            get_college_license_status(db, college)
            if college is not None
            else ("UNLICENSED", None)
        )
        section_exists = db.query(CollegeSection.id).filter(
            CollegeSection.id == challenge.section_id,
            CollegeSection.college_id == challenge.college_id,
        ).first()
        if college is None or college.is_legacy or license_status != "ACTIVE" or section_exists is None:
            db.delete(challenge)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This institution or section is no longer available.",
            )
    else:
        from app.auth.service import get_or_create_default_college
        college = get_or_create_default_college(db)

    user = User(
        full_name=challenge.full_name,
        email=email,
        password_hash=challenge.password_hash,
        college_id=challenge.college_id or college.id,
        section_id=challenge.section_id,
    )
    db.add(user)
    db.delete(challenge)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists. Sign in instead.",
        ) from exc
    db.refresh(user)
    return user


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
