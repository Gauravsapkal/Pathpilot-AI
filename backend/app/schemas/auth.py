import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.health import MetaInfo

EducationLevel = Literal[
    "class_10",
    "class_12",
    "diploma",
    "undergraduate",
    "postgraduate",
    "graduate_fresher",
]

UserRole = Literal["student", "tpo", "admin", "super_admin"]
TPOApprovalStatus = Literal["pending", "approved", "rejected", "suspended"]


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    education_level: EducationLevel = "undergraduate"
    password: str = Field(min_length=10, max_length=128)
    age_confirmed: bool

    @field_validator("password")
    @classmethod
    def validate_password_complexity(cls, value: str) -> str:
        if not any(ch.isupper() for ch in value):
            raise ValueError("Password must contain at least one uppercase letter")
        if not any(ch.isdigit() for ch in value):
            raise ValueError("Password must contain at least one digit")
        return value

    @field_validator("age_confirmed")
    @classmethod
    def validate_age_confirmed(cls, value: bool) -> bool:
        if not value:
            raise ValueError("You must confirm you are at least 13 years old")
        return value


class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)

    @field_validator("token", mode="before")
    @classmethod
    def strip_verify_token(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class EmailOnlyRequest(BaseModel):
    email: EmailStr


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=10, max_length=128)

    @field_validator("token", mode="before")
    @classmethod
    def strip_reset_token(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("new_password")
    @classmethod
    def validate_new_password_complexity(cls, value: str) -> str:
        if not any(ch.isupper() for ch in value):
            raise ValueError("Password must contain at least one uppercase letter")
        if not any(ch.isdigit() for ch in value):
            raise ValueError("Password must contain at least one digit")
        return value


class UserPublic(BaseModel):
    id: uuid.UUID
    email: EmailStr
    role: UserRole
    is_verified: bool
    is_active: bool
    ai_data_consent: bool
    tpo_approval_status: TPOApprovalStatus | None = None
    created_at: datetime
    last_login_at: datetime | None = None


class AuthSessionPayload(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserPublic


class AuthSessionResponse(BaseModel):
    data: AuthSessionPayload
    meta: MetaInfo


class UserResponse(BaseModel):
    data: UserPublic
    meta: MetaInfo


class MessagePayload(BaseModel):
    message: str


class MessageResponse(BaseModel):
    data: MessagePayload
    meta: MetaInfo


class UserPreferencesUpdate(BaseModel):
    ai_data_consent: bool


class AdminUserRoleUpdate(BaseModel):
    role: Literal["student", "admin"]
    is_active: bool | None = None


class UsersListResponse(BaseModel):
    data: list[UserPublic]
    meta: MetaInfo
