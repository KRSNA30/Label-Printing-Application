"""Authentication Pydantic schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from app.auth.password import PasswordPolicy, UsernamePolicy


class LoginRequest(BaseModel):
    username: str
    password: str

    @field_validator("username", mode="before")
    @classmethod
    def strip_username(cls, v: str) -> str:
        return UsernamePolicy(username=v).username

    @field_validator("password", mode="before")
    @classmethod
    def strip_password(cls, v: str) -> str:
        if isinstance(v, str):
            return v.strip()
        return v


class LoginResponse(BaseModel):
    success: bool
    message: str
    token: str | None = None
    username: str | None = None
    role: str | None = None
    requires_setup: bool = False
    permissions: list[str] = Field(default_factory=list)


class CreateUserRequest(BaseModel):
    username: str
    password: str
    role_name: str = "standard"

    @field_validator("username", mode="before")
    @classmethod
    def strip_username(cls, v: str) -> str:
        return UsernamePolicy(username=v).username

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        return PasswordPolicy(password=v.strip() if isinstance(v, str) else v).password


class CreateAdminRequest(BaseModel):
    username: str
    password: str

    @field_validator("username", mode="before")
    @classmethod
    def strip_username(cls, v: str) -> str:
        return UsernamePolicy(username=v).username

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        return PasswordPolicy(password=v.strip() if isinstance(v, str) else v).password


class ResetPasswordRequest(BaseModel):
    user_id: int
    new_password: str

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        return PasswordPolicy(password=v.strip() if isinstance(v, str) else v).password


class ChangeOwnPasswordRequest(BaseModel):
    current_password: str = ""
    new_password: str

    @field_validator("current_password", mode="before")
    @classmethod
    def strip_current(cls, v: str) -> str:
        if isinstance(v, str):
            return v.strip()
        return v

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        return PasswordPolicy(password=v.strip() if isinstance(v, str) else v).password


class UserResponse(BaseModel):
    id: int
    username: str
    role_name: str
    is_active: bool
    is_locked: bool

    model_config = {"from_attributes": True}
