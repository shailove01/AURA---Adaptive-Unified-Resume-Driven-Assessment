from datetime import datetime, timedelta, timezone
from hashlib import sha256
import secrets
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import delete, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.dependencies import require_platform_owner
from app.college_access import get_college_license_status, latest_college_license
from app.core.database import get_db
from app.core.rate_limit import limiter
from app.core.security import hash_password, verify_password
from app.models.college import College
from app.models.college_license import CollegeLicense
from app.models.interview import Interview
from app.models.user import User
from app.schemas.owner import (
    OwnerCollegeAccessUpdate,
    OwnerCollegeCreate,
    OwnerCollegeCreated,
    OwnerCollegeDelete,
    OwnerCollegeExtend,
    OwnerCollegeExtended,
    OwnerCollegeListItem,
    OwnerRecoveryCodeSetup,
    OwnerRecoveryStatus,
)
router = APIRouter(prefix="/owner", tags=["Platform Owner"])


def _college_view(db: Session, college: College) -> dict:
    license_status, license_record = get_college_license_status(db, college)
    user_count = db.query(func.count(User.id)).filter(
        User.college_id == college.id,
    ).scalar() or 0
    interview_count = db.query(func.count(Interview.id)).filter(
        Interview.college_id == college.id,
    ).scalar() or 0
    return {
        "id": str(college.id),
        "name": college.name,
        "slug": college.slug,
        "admin_email": college.admin_email,
        "is_legacy": college.is_legacy,
        "is_suspended": college.is_suspended,
        "license_status": license_status,
        "starts_at": license_record.starts_at if license_record else None,
        "expires_at": license_record.expires_at if license_record else None,
        "activation_claimed": license_record.claimed_at is not None
        if license_record
        else None,
        "user_count": user_count,
        "interview_count": interview_count,
        "can_delete": not college.is_legacy,
    }


def _new_license_key() -> str:
    return secrets.token_urlsafe(36)


@router.get("/colleges", response_model=list[OwnerCollegeListItem])
def list_colleges(
    db: Session = Depends(get_db),
    owner: User = Depends(require_platform_owner),
):
    colleges = db.query(College).order_by(College.name.asc()).all()
    return [_college_view(db, college) for college in colleges]


@router.get("/recovery-status", response_model=OwnerRecoveryStatus)
def get_owner_recovery_status(owner: User = Depends(require_platform_owner)):
    return {"is_configured": owner.owner_recovery_key_hash is not None}


@router.post("/recovery-code", response_model=OwnerRecoveryStatus)
def set_owner_recovery_code(
    payload: OwnerRecoveryCodeSetup,
    db: Session = Depends(get_db),
    owner: User = Depends(require_platform_owner),
):
    # Serialize simultaneous setup requests so the one-time code cannot be
    # replaced by a second request racing the first.
    owner = (
        db.query(User)
        .filter(User.id == owner.id)
        .with_for_update()
        .populate_existing()
        .first()
    )
    if owner is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Platform owner account is unavailable",
        )
    if owner.owner_recovery_key_hash is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The owner recovery code can only be set once",
        )
    if not 7 <= len(payload.recovery_code.strip()) <= 16:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Use a recovery code with 7 to 16 non-space characters",
        )
    owner.owner_recovery_key_hash = hash_password(payload.recovery_code.strip())
    owner.owner_recovery_failed_attempts = 0
    owner.owner_recovery_locked_until = None
    db.commit()
    return {"is_configured": True}


@router.post(
    "/colleges",
    response_model=OwnerCollegeCreated,
    status_code=status.HTTP_201_CREATED,
)
def create_college(
    payload: OwnerCollegeCreate,
    db: Session = Depends(get_db),
    owner: User = Depends(require_platform_owner),
):
    slug = payload.slug.strip().lower()
    if db.query(College.id).filter(College.slug == slug).first() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A college with this ID already exists",
        )

    now = datetime.now(timezone.utc)
    college = College(
        name=payload.name.strip(),
        slug=slug,
        admin_email=str(payload.admin_email).strip().lower(),
    )
    license_key = _new_license_key()
    db.add(college)
    db.flush()
    db.add(
        CollegeLicense(
            college_id=college.id,
            key_hash=sha256(license_key.encode("utf-8")).hexdigest(),
            key_prefix=license_key[:8],
            starts_at=now,
            expires_at=now + timedelta(days=payload.duration_days),
            created_by_user_id=owner.id,
        )
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A college with this ID already exists",
        ) from exc
    db.refresh(college)
    return {
        **_college_view(db, college),
        "activation_key": license_key,
    }


@router.post(
    "/colleges/{college_id}/extend",
    response_model=OwnerCollegeExtended,
)
def extend_college_access(
    college_id: UUID,
    payload: OwnerCollegeExtend,
    db: Session = Depends(get_db),
    owner: User = Depends(require_platform_owner),
):
    college = db.get(College, college_id)
    if college is None or college.is_legacy:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="College not found",
        )

    now = datetime.now(timezone.utc)
    license_record = latest_college_license(db, college.id)
    new_key: str | None = None
    if license_record is None or license_record.revoked_at is not None:
        new_key = _new_license_key()
        license_record = CollegeLicense(
            college_id=college.id,
            key_hash=sha256(new_key.encode("utf-8")).hexdigest(),
            key_prefix=new_key[:8],
            starts_at=now,
            expires_at=now + timedelta(days=payload.duration_days),
            created_by_user_id=owner.id,
        )
        db.add(license_record)
    else:
        expiry = license_record.expires_at
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        license_record.expires_at = max(expiry, now) + timedelta(
            days=payload.duration_days
        )

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not extend this college license",
        ) from exc
    db.refresh(college)
    return {
        **_college_view(db, college),
        "activation_key": new_key,
    }


@router.patch(
    "/colleges/{college_id}/access",
    response_model=OwnerCollegeExtended,
)
def update_college_access(
    college_id: UUID,
    payload: OwnerCollegeAccessUpdate,
    db: Session = Depends(get_db),
    owner: User = Depends(require_platform_owner),
):
    college = db.get(College, college_id)
    if college is None or college.is_legacy:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="College not found",
        )

    now = datetime.now(timezone.utc)
    activation_key: str | None = None
    license_record = latest_college_license(db, college.id)

    if payload.is_suspended:
        college.is_suspended = True
        if (
            license_record is not None
            and license_record.claimed_at is None
            and license_record.revoked_at is None
        ):
            # Unused activation credentials become permanently invalid at suspension.
            license_record.revoked_at = now
    else:
        if (
            college.is_suspended
            and license_record is not None
            and license_record.revoked_at is not None
            and license_record.claimed_at is None
        ):
            old_expiry = license_record.expires_at
            if old_expiry.tzinfo is None:
                old_expiry = old_expiry.replace(tzinfo=timezone.utc)
            if old_expiry > now:
                activation_key = _new_license_key()
                db.add(
                    CollegeLicense(
                        college_id=college.id,
                        key_hash=sha256(activation_key.encode("utf-8")).hexdigest(),
                        key_prefix=activation_key[:8],
                        starts_at=now,
                        expires_at=old_expiry,
                        created_by_user_id=owner.id,
                        created_at=now,
                    )
                )
        college.is_suspended = False

    db.commit()
    db.refresh(college)
    return {**_college_view(db, college), "activation_key": activation_key}


@router.post(
    "/colleges/{college_id}/revoke",
    response_model=OwnerCollegeListItem,
)
def revoke_college_license(
    college_id: UUID,
    db: Session = Depends(get_db),
    owner: User = Depends(require_platform_owner),
):
    college = db.get(College, college_id)
    if college is None or college.is_legacy:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="College not found",
        )

    license_record = latest_college_license(db, college.id)
    if license_record is None or license_record.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This college has no active license to revoke",
        )

    license_record.revoked_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(college)
    return _college_view(db, college)


@router.delete("/colleges/{college_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("3/hour")
def delete_college_workspace(
    college_id: UUID,
    request: Request,
    payload: OwnerCollegeDelete,
    db: Session = Depends(get_db),
    owner: User = Depends(require_platform_owner),
):
    if not verify_password(payload.current_password, owner.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Current password is incorrect",
            headers={"WWW-Authenticate": "Bearer"},
        )

    college = (
        db.query(College)
        .filter(College.id == college_id)
        .with_for_update()
        .first()
    )
    if college is None or college.is_legacy:
        raise HTTPException(status_code=404, detail="College not found")
    if payload.confirm_name.strip() != college.name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Workspace name confirmation does not match",
        )

    try:
        # Remove interview roots first; turn and coding-submission rows cascade
        # from their interview foreign keys. User-linked audit references use
        # SET NULL, and college-owned keys, sections, and invitations cascade
        # when the workspace row is removed below.
        db.execute(
            delete(Interview).where(Interview.college_id == college.id)
        )
        db.execute(
            delete(User).where(User.college_id == college.id)
        )
        db.delete(college)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not safely delete this workspace and its records",
        ) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
