"""Shapes of the data going in and out of the API."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.models import Role

Username = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_lower=True, pattern=r"^[A-Za-z0-9._-]{3,50}$"),
]
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Department = Annotated[str, StringConstraints(strip_whitespace=True, max_length=50)]
NewPassword = Annotated[str, Field(min_length=10, max_length=128)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")  # unknown fields are rejected


class LoginIn(Input):
    username: Annotated[
        str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1, max_length=50)
    ]
    password: Annotated[str, Field(min_length=1, max_length=128)]


class UserCreate(Input):
    username: Username
    full_name: FullName
    department: Department | None = None
    password: NewPassword
    role: Role


class UserUpdate(Input):
    full_name: FullName | None = None
    department: Department | None = None
    password: NewPassword | None = None
    role: Role | None = None
    active: bool | None = None

    @model_validator(mode="after")
    def no_nulls(self):
        for name in self.model_fields_set - {"department"}:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be empty")
        return self


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    full_name: str
    department: str | None
    role: Role
    active: bool


class UserPage(BaseModel):
    items: list[UserOut]
    total: int
    page: int
    page_size: int


class IssueTypeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    team: str
