from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ConnectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    project_id: UUID
    environment_id: UUID
    credential_id: UUID
    token_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    project_name: str = Field(min_length=1, max_length=255, pattern=r"^[^\x00-\x1f\x7f]+$")
    environment_name: str = Field(min_length=1, max_length=255, pattern=r"^[^\x00-\x1f\x7f]+$")
    capture_content: bool = Field(strict=True)
    create_project: bool = Field(strict=True)
    create_environment: bool = Field(strict=True)


class ExploreConfirmation(BaseModel):
    attempt: str = Field(pattern=r"^[0-9a-f]{64}$")
    project_id: str = Field(min_length=1, max_length=36)
    environment_id: str = Field(min_length=1, max_length=36)


class LoginRequest(BaseModel):
    username: str = Field(max_length=255)
    password: str = Field(max_length=1024)


class InvitationAcceptance(LoginRequest):
    token: str = Field(max_length=256)


class AccessibleEnvironmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str


class AccessibleProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    environments: list[AccessibleEnvironmentResponse]


class PersonalIdentityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    actor_id: str
    workspace_id: str
    project_id: str
    application_id: str
    environment_id: str


class SharedIdentityResponse(BaseModel):
    actor_id: str
    csrf_token: str


class LoginResponse(BaseModel):
    csrf_token: str


class LogoutResponse(BaseModel):
    status: Literal["logged out"] = "logged out"


class ProjectResponse(BaseModel):
    id: str


class InvitationResponse(BaseModel):
    token: str


class InvitationAcceptedResponse(BaseModel):
    actor_id: str


class IngestionCredentialResponse(BaseModel):
    id: str
    token: str


class CredentialRevokedResponse(BaseModel):
    status: Literal["revoked"] = "revoked"
