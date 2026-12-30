import re
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

USERNAME_PATTERN = re.compile(r"^[a-zA-Z0-9_.-]{3,32}$")


def validate_password_strength(value: str) -> str:
    if len(value) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if len(value) > 128:
        raise ValueError("Password must not exceed 128 characters.")
    if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
        raise ValueError("Password must contain at least one letter and one number.")
    return value


class RegisterRequest(BaseModel):
    email: EmailStr
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=2, max_length=80)
    branch: str | None = Field(default=None, max_length=80)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not USERNAME_PATTERN.match(cleaned):
            raise ValueError(
                "Username must be 3–32 characters and use only letters, numbers, '.', '_', or '-'."
            )
        return cleaned

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return validate_password_strength(value)

    @field_validator("display_name")
    @classmethod
    def clean_display_name(cls, value: str) -> str:
        return value.strip()


class LoginRequest(BaseModel):
    identifier: str = Field(min_length=3, max_length=255, description="Email or username")
    password: str = Field(min_length=1, max_length=128)


class TokenVerifyRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)


class EmailRequest(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class PasswordResetConfirmRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return validate_password_strength(value)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return validate_password_strength(value)


class DeactivateAccountRequest(BaseModel):
    password: str = Field(min_length=1, max_length=128)


class UpdateAccountStatusRequest(BaseModel):
    status: Literal["active", "suspended", "deactivated"]


class ProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    display_name: str
    bio: str | None
    branch: str | None
    institution: str | None
    learning_goals: str | None
    avatar_url: str | None
    privacy_profile_visibility: str
    privacy_show_email: bool
    privacy_show_activity: bool
    updated_at: datetime


class UpdateProfileRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=80)
    bio: str | None = Field(default=None, max_length=500)
    branch: str | None = Field(default=None, max_length=80)
    institution: str | None = Field(default=None, max_length=120)
    learning_goals: str | None = Field(default=None, max_length=500)
    privacy_profile_visibility: Literal["public", "members", "private"] | None = None
    privacy_show_email: bool | None = None
    privacy_show_activity: bool | None = None


class UserSummaryResponse(BaseModel):
    id: UUID
    email: str
    username: str
    role: str
    status: str
    is_email_verified: bool
    email_verified_at: datetime | None
    last_login_at: datetime | None
    created_at: datetime
    profile: ProfileResponse


class PublicProfileResponse(BaseModel):
    username: str
    display_name: str
    role: str
    bio: str | None
    branch: str | None
    institution: str | None
    learning_goals: str | None
    avatar_url: str | None
    email: str | None = None
    joined_at: datetime


class SessionResponse(BaseModel):
    id: UUID
    user_agent: str | None
    ip_address: str | None
    created_at: datetime
    last_used_at: datetime
    expires_at: datetime
    is_current: bool


class MessageResponse(BaseModel):
    message: str
