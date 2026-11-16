from datetime import datetime, timezone
from hashlib import sha256

from sqlalchemy.orm import Session

from app.models.college import College
from app.models.college_license import CollegeLicense


def hash_college_license_key(key: str) -> str:
    return sha256(key.strip().encode("utf-8")).hexdigest()


def latest_college_license(
    db: Session,
    college_id,
) -> CollegeLicense | None:
    return (
        db.query(CollegeLicense)
        .filter(CollegeLicense.college_id == college_id)
        .order_by(CollegeLicense.created_at.desc())
        .first()
    )


def get_college_license_status(
    db: Session,
    college: College,
    now: datetime | None = None,
) -> tuple[str, CollegeLicense | None]:
    if college.is_legacy:
        return "LEGACY", None
    if college.is_suspended:
        return "SUSPENDED", latest_college_license(db, college.id)

    license_record = latest_college_license(db, college.id)
    if license_record is None:
        return "UNLICENSED", None
    if license_record.revoked_at is not None:
        return "REVOKED", license_record

    current_time = now or datetime.now(timezone.utc)
    if license_record.starts_at.tzinfo is None:
        license_start = license_record.starts_at.replace(tzinfo=timezone.utc)
    else:
        license_start = license_record.starts_at
    if license_record.expires_at.tzinfo is None:
        license_expiry = license_record.expires_at.replace(tzinfo=timezone.utc)
    else:
        license_expiry = license_record.expires_at

    if current_time < license_start:
        return "SCHEDULED", license_record
    if current_time >= license_expiry:
        return "EXPIRED", license_record
    return "ACTIVE", license_record


def college_access_is_active(db: Session, college: College) -> bool:
    status, _ = get_college_license_status(db, college)
    return status in {"LEGACY", "ACTIVE"}
