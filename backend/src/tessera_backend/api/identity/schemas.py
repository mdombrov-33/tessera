from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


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
