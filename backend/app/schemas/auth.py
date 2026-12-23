"""Public shapes for platform sessions and workspace membership."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

from backend.app.core.auth import Role, normalize_login_name


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    login_name: str = Field(min_length=1, max_length=64)
    password: SecretStr = Field(min_length=1, max_length=1024)

    @field_validator("login_name", mode="before")
    @classmethod
    def normalize_login(cls, value: object) -> object:
        return normalize_login_name(value) if isinstance(value, str) else value


class SessionView(BaseModel):
    user_id: UUID
    login_name: str
    expires_at: datetime


class WorkspaceView(BaseModel):
    id: UUID
    slug: str
    name: str
    role: Role


class MemberView(BaseModel):
    user_id: UUID
    login_name: str
    role: Role
    created_at: datetime


class ChangeRole(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Role
