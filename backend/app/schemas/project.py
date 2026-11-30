from datetime import datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)

from app.schemas.user import UserBrief


class ProjectCreate(BaseModel):
    name: str = Field(min_length=3, max_length=150)
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 3:
            raise ValueError("Project name must be at least 3 characters")
        return v


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=150)
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str | None) -> str | None:
        if v is None:
            raise ValueError("Project name cannot be empty")
        v = v.strip()
        if len(v) < 3:
            raise ValueError("Project name must be at least 3 characters")
        return v


class ProjectPermissions(BaseModel):
    """What the current user may do — computed by the PBAC engine so the
    frontend can show/hide buttons without duplicating any rules."""

    can_update: bool
    can_delete: bool
    can_manage_members: bool
    can_create_task: bool


class TaskCounts(BaseModel):
    total: int = 0
    todo: int = 0
    in_progress: int = 0
    completed: int = 0


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    owner: UserBrief
    created_at: datetime
    updated_at: datetime
    member_count: int = 0
    task_counts: TaskCounts = TaskCounts()
    permissions: ProjectPermissions | None = None


class MemberAdd(BaseModel):
    """Add a member by user id or by email (one of the two)."""

    user_id: int | None = None
    email: EmailStr | None = None

    @model_validator(mode="after")
    def one_of(self):
        if (self.user_id is None) == (self.email is None):
            raise ValueError("Provide exactly one of user_id or email")
        if self.email:
            self.email = self.email.lower()
        return self


class MemberOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user: UserBrief
    joined_at: datetime
    is_owner: bool = False
