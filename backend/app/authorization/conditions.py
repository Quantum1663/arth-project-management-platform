"""
Named conditions used by the policy file.

Every condition has the same signature:

    condition(user, resource, ctx) -> bool

- user:     the logged-in User
- resource: the Project or Task being acted on
- ctx:      AuthContext (database session + policy settings)

Conditions are registered with @condition and referenced by name in
policies.yaml. They only answer yes/no questions about attributes —
ownership, membership, task state — which is what makes this PBAC/ABAC
rather than role-based access control.
"""
from collections.abc import Callable
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Attachment, Project, ProjectMember, Task, TaskStatus, User


@dataclass
class AuthContext:
    db: Session
    settings: dict = field(default_factory=dict)


ConditionFn = Callable[[User, object, AuthContext], bool]
CONDITIONS: dict[str, ConditionFn] = {}


def condition(fn: ConditionFn) -> ConditionFn:
    """Decorator that registers a function under its own name."""
    CONDITIONS[fn.__name__] = fn
    return fn


# ---- helpers ---------------------------------------------------------------

def _project_id(resource) -> int:
    if isinstance(resource, Project):
        return resource.id
    if isinstance(resource, Task):
        return resource.project_id
    if isinstance(resource, Attachment):
        return resource.task.project_id
    raise TypeError(f"Unsupported resource type: {type(resource).__name__}")


def _owner_id(resource, ctx: AuthContext) -> int:
    if isinstance(resource, Project):
        return resource.owner_id
    project = ctx.db.get(Project, _project_id(resource))
    return project.owner_id if project else -1


# ---- membership / ownership ------------------------------------------------

@condition
def is_project_member(user: User, resource, ctx: AuthContext) -> bool:
    stmt = select(ProjectMember.id).where(
        ProjectMember.project_id == _project_id(resource),
        ProjectMember.user_id == user.id,
    )
    return ctx.db.scalar(stmt) is not None


@condition
def is_project_owner(user: User, resource, ctx: AuthContext) -> bool:
    return _owner_id(resource, ctx) == user.id


# ---- task attributes -------------------------------------------------------

@condition
def is_task_creator(user: User, task: Task, ctx: AuthContext) -> bool:
    return task.created_by == user.id


@condition
def is_task_assignee(user: User, task: Task, ctx: AuthContext) -> bool:
    return task.assignee_id is not None and task.assignee_id == user.id


@condition
def task_status_is_todo(user: User, task: Task, ctx: AuthContext) -> bool:
    return task.status == TaskStatus.TODO


@condition
def task_has_assignee(user: User, task: Task, ctx: AuthContext) -> bool:
    return task.assignee_id is not None


@condition
def task_has_required_fields(user: User, task: Task, ctx: AuthContext) -> bool:
    required = ctx.settings.get("task_required_fields_for_completion", [])
    for field_name in required:
        value = getattr(task, field_name, None)
        if value is None or (isinstance(value, str) and not value.strip()):
            return False
    return True


# ---- attachments -------------------------------------------------------------

@condition
def is_attachment_uploader(user: User, attachment: Attachment, ctx: AuthContext) -> bool:
    return attachment.uploaded_by == user.id
