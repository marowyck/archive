"""Request bodies and serialisers. Responses are built explicitly, field by field."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, EmailStr, Field, StringConstraints

from .models import Workspace

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
Password = Annotated[str, StringConstraints(min_length=10, max_length=200)]
Email = Annotated[EmailStr, AfterValidator(str.lower)]
Color = Literal["lavender", "apricot", "mint", "sky"]
Mark = Literal["orbit", "strata", "lattice", "lens", "spiral", "beacon"]
Role = Literal["viewer", "editor", "owner"]


class Register(BaseModel):
    name: Name
    email: Email
    password: Password


class Login(BaseModel):
    email: Email
    password: str = Field(max_length=200)


class ProfileUpdate(BaseModel):
    name: Name


class PasswordChange(BaseModel):
    current: str = Field(max_length=200)
    new: Password


class AccountDelete(BaseModel):
    email: Email


class WorkspaceCreate(BaseModel):
    name: Name
    description: Description = ""
    color: Color = "lavender"
    mark: Mark = "orbit"


class WorkspaceUpdate(BaseModel):
    name: Name | None = None
    description: Description | None = None
    color: Color | None = None
    mark: Mark | None = None


class RoleChange(BaseModel):
    role: Role


class InvitationCreate(BaseModel):
    role: Literal["viewer", "editor"] = "viewer"


def workspace_out(workspace: Workspace, role: str) -> dict[str, Any]:
    names = ("id", "name", "description", "color", "mark", "created_at")
    return {name: getattr(workspace, name) for name in names} | {"role": role}
