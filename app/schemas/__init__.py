from datetime import datetime, timezone
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

Name = Annotated[str, Field(min_length=1, max_length=100)]
Password = Annotated[str, Field(min_length=8, max_length=128)]


class Input(BaseModel):
    @field_validator("*", mode="before")
    @classmethod
    def strip_names(cls, value, info):
        if isinstance(value, str) and info.field_name in {
            "username",
            "first_name",
            "last_name",
            "name",
            "title",
        }:
            return value.strip()
        return value

    model_config = ConfigDict(extra="forbid")


class Login(Input):
    username: str = Field(min_length=3, max_length=50)
    password: Password


class Register(Login):
    first_name: Name
    last_name: Name


class PasswordChange(Input):
    old_password: Password
    new_password: Password


class Refresh(Input):
    refresh_token: str = Field(min_length=20, max_length=256)


class CategoryInput(Input):
    name: Name


class TaskInput(Input):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)
    category_id: int | None = Field(
        default=None, gt=0, le=2**63 - 1, strict=True
    )
    priority: int = Field(default=2, ge=1, le=3, strict=True)
    due_at: datetime | None = None

    @field_validator("due_at")
    @classmethod
    def timezone_required(cls, value):
        if value is not None:
            if value.tzinfo is None:
                raise ValueError("Specify timezone")
            try:
                return value.astimezone(timezone.utc)
            except OverflowError as exc:
                raise ValueError("Date outside UTC range") from exc
        return value


class TaskUpdate(TaskInput):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    priority: int | None = Field(default=None, ge=1, le=3, strict=True)

    @model_validator(mode="after")
    def reject_nulls(self):
        if not self.model_fields_set:
            raise ValueError("Specify at least one field")
        for name in ("title", "description", "priority"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class Status(Input):
    completed: bool = Field(strict=True)
    duration_minutes: int | None = Field(
        default=None, strict=True, gt=0, le=525600
    )

    @model_validator(mode="after")
    def validate_duration(self):
        if self.completed != (self.duration_minutes is not None):
            raise ValueError(
                "Completed tasks require actual duration; open tasks do not"
            )
        return self


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    first_name: str
    last_name: str
    username: str


class CategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    description: str
    category_id: int | None
    priority: int
    due_at: datetime | None
    completed: bool
    duration_minutes: int | None
