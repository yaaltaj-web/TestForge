from datetime import datetime
import re
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


_UPPER_RE = re.compile(r"[A-Z]")
_LOWER_RE = re.compile(r"[a-z]")
_DIGIT_RE = re.compile(r"\d")
_SPECIAL_RE = re.compile(r"[^A-Za-z0-9\s]")


def validate_password_rules(password: str) -> str:
    """Enforce password complexity and bcrypt 72-byte length rules."""
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long")
    if len(password.encode("utf-8")) > 72:
        raise ValueError("Password must not exceed 72 bytes")
    if not _UPPER_RE.search(password):
        raise ValueError("Password must include at least one uppercase letter")
    if not _LOWER_RE.search(password):
        raise ValueError("Password must include at least one lowercase letter")
    if not _DIGIT_RE.search(password):
        raise ValueError("Password must include at least one digit")
    if not _SPECIAL_RE.search(password):
        raise ValueError("Password must include at least one special character")
    return password


def _clean_name(value: str) -> str:
    cleaned = " ".join(value.strip().split())
    if len(cleaned) < 2:
        raise ValueError("Name must be at least 2 characters long")
    if len(cleaned) > 120:
        raise ValueError("Name must not exceed 120 characters")
    return cleaned


class RegisterRequest(BaseModel):
    """Payload for POST /auth/register (FR-1)."""

    name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=72, repr=False)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        return _clean_name(value)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return validate_password_rules(value)


class LoginRequest(BaseModel):
    """Payload for POST /auth/login (FR-2)."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=72, repr=False)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class UpdateProfileRequest(BaseModel):
    """Payload for PUT /auth/profile (FR-3)."""

    name: str = Field(..., min_length=2, max_length=120)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        return _clean_name(value)


class ChangePasswordRequest(BaseModel):
    """Payload for PUT /auth/password (FR-3)."""

    current_password: str = Field(..., min_length=1, max_length=72, repr=False)
    new_password: str = Field(..., min_length=8, max_length=72, repr=False)

    @field_validator("new_password")
    @classmethod
    def check_new_password(cls, value: str) -> str:
        return validate_password_rules(value)


class UserOut(BaseModel):
    """Public representation of an authenticated user."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    role: str
    created_at: datetime


class AuthResponse(BaseModel):
    """Response returned on successful registration or login."""

    user: UserOut
    token: str
    token_type: str = "bearer"


class MessageResponse(BaseModel):
    """Standard status message response."""

    message: str
