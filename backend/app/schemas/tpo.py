import re
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.health import MetaInfo

TPOApprovalStatus = Literal["pending", "approved", "rejected", "suspended"]


class TPORegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    official_email: EmailStr
    institution_name: str = Field(min_length=2, max_length=220)
    department: str = Field(min_length=2, max_length=150)
    designation: str = Field(min_length=2, max_length=120)
    contact_number: str = Field(min_length=7, max_length=30)
    password: str = Field(min_length=10, max_length=128)

    @field_validator("contact_number")
    @classmethod
    def validate_contact_number(cls, value: str) -> str:
        cleaned = value.strip()
        if not re.fullmatch(r"[+\d()\-\s]{7,30}", cleaned):
            raise ValueError("Enter a valid institutional contact number")
        digits = re.sub(r"\D", "", cleaned)
        if len(digits) < 7 or len(digits) > 15:
            raise ValueError("Contact number must contain 7 to 15 digits")
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_password_complexity(cls, value: str) -> str:
        if not any(ch.isupper() for ch in value):
            raise ValueError("Password must contain at least one uppercase letter")
        if not any(ch.isdigit() for ch in value):
            raise ValueError("Password must contain at least one digit")
        return value


class TPOProfileUpdate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    institution_name: str = Field(min_length=2, max_length=220)
    department: str = Field(min_length=2, max_length=150)
    designation: str = Field(min_length=2, max_length=120)
    contact_number: str = Field(min_length=7, max_length=30)

    @field_validator("contact_number")
    @classmethod
    def validate_contact_number(cls, value: str) -> str:
        cleaned = value.strip()
        if not re.fullmatch(r"[+\d()\-\s]{7,30}", cleaned):
            raise ValueError("Enter a valid institutional contact number")
        digits = re.sub(r"\D", "", cleaned)
        if len(digits) < 7 or len(digits) > 15:
            raise ValueError("Contact number must contain 7 to 15 digits")
        return cleaned


class TPOProfilePayload(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    full_name: str
    official_email: EmailStr
    institution_name: str
    department: str
    designation: str
    contact_number: str
    approval_status: TPOApprovalStatus
    approved_at: datetime | None = None
    rejection_reason: str | None = None
    created_at: datetime
    updated_at: datetime


class TPOProfileResponse(BaseModel):
    data: TPOProfilePayload
    meta: MetaInfo
