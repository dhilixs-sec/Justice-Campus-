"""Pydantic schemas with strict validation."""
from __future__ import annotations

from typing import List, Optional
from pydantic import BaseModel, Field, field_validator

from backend.config import COMPLAINT_CATEGORIES, COMPLAINT_PRIORITIES, COMPLAINT_STATUSES


def _validate_email(v: str) -> str:
    email = v.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1] or len(email) > 160 or " " in email:
        raise ValueError("Please provide a valid email address.")
    return email


def _validate_password_strength(v: str) -> str:
    if len(v) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if len(v) > 128:
        raise ValueError("Password is too long.")
    if not any(c.isalpha() for c in v) or not any(c.isdigit() for c in v):
        raise ValueError("Password must contain at least one letter and one number.")
    return v


class StudentRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=8, max_length=128)
    register_number: str = Field(..., min_length=3, max_length=50)
    academic_dept: str = Field(..., min_length=2, max_length=120)
    year_of_study: str = Field(..., min_length=1, max_length=20)
    phone: Optional[str] = Field(default="", max_length=30)

    _email_ok = field_validator("email")(_validate_email)
    _pw_ok = field_validator("password")(_validate_password_strength)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=160)
    password: str = Field(..., min_length=1, max_length=128)
    expected_role: Optional[str] = Field(default=None)

    _email_ok = field_validator("email")(_validate_email)


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    academic_dept: Optional[str] = Field(default=None, min_length=2, max_length=120)
    year_of_study: Optional[str] = Field(default=None, min_length=1, max_length=20)
    phone: Optional[str] = Field(default=None, max_length=30)
    preferred_lang: Optional[str] = Field(default=None)

    @field_validator("preferred_lang")
    @classmethod
    def _lang_ok(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        if v not in {"en", "ta"}:
            raise ValueError("Language must be 'en' or 'ta'.")
        return v


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)

    _pw_ok = field_validator("new_password")(_validate_password_strength)


class EvidenceUploadPayload(BaseModel):
    filename: str = Field(..., min_length=1, max_length=200)
    content_type: Optional[str] = Field(default="application/octet-stream", max_length=100)
    data_base64: str = Field(..., min_length=1)


class ComplaintCreateRequest(BaseModel):
    title: str = Field(..., min_length=5, max_length=180)
    category: str = Field(..., min_length=2, max_length=60)
    suggested_category: Optional[str] = Field(default=None, max_length=60)
    description: str = Field(..., min_length=20, max_length=5000)
    location: Optional[str] = Field(default="", max_length=180)
    incident_date: Optional[str] = Field(default=None, max_length=20)
    priority: str = Field(default="Medium")
    is_anonymous: bool = Field(default=False)
    evidence: List[EvidenceUploadPayload] = Field(default_factory=list)

    @field_validator("category")
    @classmethod
    def _cat_ok(cls, v: str) -> str:
        if v not in COMPLAINT_CATEGORIES:
            raise ValueError(f"Category must be one of: {', '.join(COMPLAINT_CATEGORIES)}")
        return v

    @field_validator("priority")
    @classmethod
    def _prio_ok(cls, v: str) -> str:
        if v not in COMPLAINT_PRIORITIES:
            raise ValueError(f"Priority must be one of: {', '.join(COMPLAINT_PRIORITIES)}")
        return v


class StudentFollowUpRequest(BaseModel):
    note: str = Field(..., min_length=3, max_length=2000)


class AdminAssignRequest(BaseModel):
    authority_id: int = Field(..., gt=0)
    note: Optional[str] = Field(default="", max_length=1000)


class AdminStatusUpdateRequest(BaseModel):
    status: str = Field(...)
    action_title: Optional[str] = Field(default="", max_length=160)
    note: str = Field(default="", max_length=2000)
    resolution_notes: Optional[str] = Field(default=None, max_length=3000)
    priority: Optional[str] = Field(default=None)
    is_internal: bool = Field(default=False)

    @field_validator("status")
    @classmethod
    def _status_ok(cls, v: str) -> str:
        if v not in COMPLAINT_STATUSES:
            raise ValueError(f"Status must be one of: {', '.join(COMPLAINT_STATUSES)}")
        return v

    @field_validator("priority")
    @classmethod
    def _prio_ok(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in COMPLAINT_PRIORITIES:
            raise ValueError(f"Priority must be one of: {', '.join(COMPLAINT_PRIORITIES)}")
        return v


class AdminEscalateRequest(BaseModel):
    reason: str = Field(..., min_length=5, max_length=1000)


class UnmaskRequest(BaseModel):
    justification: str = Field(..., min_length=10, max_length=500)


class SuggestCategoryRequest(BaseModel):
    title: str = Field(default="", max_length=200)
    description: str = Field(default="", max_length=3000)


class ContactRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=160)
    subject: str = Field(..., min_length=3, max_length=180)
    message: str = Field(..., min_length=10, max_length=2500)

    _email_ok = field_validator("email")(_validate_email)
