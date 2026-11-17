from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class UserRegister(BaseModel):
    full_name: str = Field(min_length=3, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    workspace_id: str | None = Field(default=None, min_length=1, max_length=100)
    section_id: UUID | None = None


class RegistrationOtpVerifyRequest(BaseModel):
    email: EmailStr
    code: str = Field(pattern=r"^\d{6}$")


class CandidatePasswordResetRequest(BaseModel):
    email: EmailStr


class CandidatePasswordResetConfirm(BaseModel):
    email: EmailStr
    code: str = Field(pattern=r"^\d{6}$")
    new_password: str = Field(min_length=8, max_length=128)


class RegistrationOtpResponse(BaseModel):
    message: str
    verification_required: bool = True
    expires_in_seconds: int = 600


class CandidateSectionOption(BaseModel):
    id: UUID
    name: str
    mentor_name: str | None


class CandidateInstitutionSectionsResponse(BaseModel):
    workspace_id: str
    college_name: str
    sections: list[CandidateSectionOption]


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str


class CurrentUserResponse(BaseModel):
    id: UUID
    email: EmailStr
    full_name: str
    is_admin: bool
    is_faculty: bool
    is_platform_owner: bool = False


class CollegeActivationRequest(BaseModel):
    license_key: str = Field(min_length=32, max_length=128)


class CollegeActivationPreviewResponse(BaseModel):
    college_name: str


class CollegeAccountActivationRequest(CollegeActivationRequest):
    full_name: str = Field(min_length=3, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class CollegeAccountActivationResponse(BaseModel):
    college_name: str
    email: EmailStr


class FacultyInvitationAcceptRequest(BaseModel):
    invitation_code: str = Field(min_length=32, max_length=128)
    password: str = Field(min_length=8, max_length=128)


class FacultyInvitationAcceptResponse(BaseModel):
    college_name: str
    email: EmailStr


class OwnerCredentialUpdate(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_email: EmailStr | None = None
    new_password: str | None = Field(default=None, min_length=8, max_length=128)


class OwnerRecoveryResetRequest(BaseModel):
    email: EmailStr
    # Keep accepting older recovery codes that may have been created before
    # the new 7–16 character setup limit was introduced.
    recovery_code: str = Field(min_length=7, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class OwnerRecoveryResetResponse(BaseModel):
    message: str
