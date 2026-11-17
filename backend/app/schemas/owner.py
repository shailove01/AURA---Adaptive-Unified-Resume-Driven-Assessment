from datetime import datetime
from pydantic import BaseModel, EmailStr, Field


class OwnerCollegeCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    slug: str = Field(
        min_length=2,
        max_length=100,
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
    )
    admin_email: EmailStr
    duration_days: int = Field(ge=1, le=3650)


class OwnerCollegeExtend(BaseModel):
    duration_days: int = Field(ge=1, le=3650)


class OwnerCollegeAccessUpdate(BaseModel):
    is_suspended: bool


class OwnerCollegeDelete(BaseModel):
    confirm_name: str = Field(min_length=2, max_length=160)
    current_password: str = Field(min_length=1, max_length=128)


class OwnerRecoveryCodeSetup(BaseModel):
    recovery_code: str = Field(min_length=7, max_length=16)


class OwnerRecoveryStatus(BaseModel):
    is_configured: bool


class OwnerCollegeListItem(BaseModel):
    id: str
    name: str
    slug: str
    admin_email: str | None
    is_legacy: bool
    is_suspended: bool
    license_status: str
    starts_at: datetime | None
    expires_at: datetime | None
    activation_claimed: bool | None
    user_count: int
    interview_count: int
    can_delete: bool


class OwnerCollegeCreated(OwnerCollegeListItem):
    activation_key: str


class OwnerCollegeExtended(OwnerCollegeListItem):
    activation_key: str | None
