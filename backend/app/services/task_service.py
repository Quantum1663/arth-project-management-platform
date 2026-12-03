"""
Task business logic.

Authorization is always one call to authorize(); this file never checks
ownership or membership itself. What it *does* check are business rules that
are not about "who" — e.g. an assignee must belong to the project.
"""
import logging
from datetime import date

from sqlalchemy import case, or_, select
from sqlalchemy.orm import Session

from app.authorization.engine import authorize, can
from app.core.exceptions import BusinessRuleError, NotFoundError, PermissionDeniedError
from app.models import ProjectMember, Task, TaskPriority, TaskStatus, User
from app.schemas.task import SortOrder, TaskCreate, TaskSortField, TaskUpdate
from app.services import activity_service as activity
from app.services.pagination import paginate
from app.services.project_service import load_visible_project

logger = logging.getLogger(__name__)

_PRIORITY_RANK = case(
    (Task.priority == TaskPriority.LOW, 1),
    (Task.priority == TaskPriority.MEDIUM, 2),
    (Task.priority == TaskPriority.HIGH, 3),
)


# ---- helpers -----------------------------------------------------------------

def _ensure_assignee_is_member(db: Session, project_id: int, assignee_id: int | None) -> None:
    if assignee_id is None:
        return
    is_member = db.scalar(select(ProjectMember.id).where(
        ProjectMember.project_id == project_id, ProjectMember.user_id == assignee_id))
    if not is_member:
        raise BusinessRuleError("The assignee must be a member of this project",
                                details=[{"field": "assignee_id", "message": "Not a project member"}])


def get_task_or_404(db: Session, task_id: int) -> Task:
    task = db.get(Task, task_id)
    if task is None:
        raise NotFoundError("Task not found")
    return task


def task_permissions(db: Session, user: User, task: Task) -> dict:
    can_update = can(user, "task:update", task, db)
    return {
        "can_update": can_update,
        "can_delete": can(user, "task:delete", task, db),
        # Completing is an update, so both policies must pass
        "can_complete": can_update and can(user, "task:complete", task, db),
        "can_attach": can(user, "attachment:create", task, db),
    }


def to_out(db: Session, user: User, task: Task) -> dict:
    return {
        "id": task.id, "project_id": task.project_id, "title": task.title,
        "description": task.description, "status": task.status, "priority": task.priority,
        "due_date": task.due_date, "creator": task.creator, "assignee": task.assignee,
        "created_at": task.created_at, "updated_at": task.updated_at,
        "is_overdue": bool(task.due_date and task.due_date < date.today()
                           and task.status != TaskStatus.COMPLETED),
        "permissions": task_permissions(db, user, task),
    }


# ---- queries -----------------------------------------------------------------

def list_tasks(
    db: Session, user: User, project_id: int, *,
    search: str | None, status: TaskStatus | None, priority: TaskPriority | None,
    assignee_id: int | None, sort_by: TaskSortField, order: SortOrder, page: int, page_size: int,
) -> dict:
    project = load_visible_project(db, user, project_id)
    authorize(user, "task:view", project, db)

    stmt = select(Task).where(Task.project_id == project.id)

    # Filters combine with AND, so status + priority + search all apply together
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(or_(Task.title.ilike(pattern), Task.description.ilike(pattern)))
    if status:
        stmt = stmt.where(Task.status == status)
    if priority:
        stmt = stmt.where(Task.priority == priority)
    if assignee_id is not None:
        stmt = stmt.where(Task.assignee_id == assignee_id)

    column = _PRIORITY_RANK if sort_by == TaskSortField.priority else getattr(Task, sort_by.value)
    sort = column.asc() if order == SortOrder.asc else column.desc()
    # nulls_last keeps tasks without a due date at the bottom; id makes paging stable
    stmt = stmt.order_by(sort.nulls_last(), Task.id.desc())

    result = paginate(db, stmt, page, page_size)
    result["items"] = [to_out(db, user, t) for t in result["items"]]
    return result


def get_task(db: Session, user: User, task_id: int) -> Task:
    task = get_task_or_404(db, task_id)
    authorize(user, "task:view", task, db)
    return task


# ---- activity helpers ----------------------------------------------------------

_LABELS = {"todo": "Todo", "in_progress": "In Progress", "completed": "Completed",
           "low": "Low", "medium": "Medium", "high": "High"}


def _readable(db: Session, field: str, value):
    if value is None:
        return "none"
    if field == "assignee_id":
        u = db.get(User, value)
        return u.name if u else f"user {value}"
    if hasattr(value, "value"):                  # enums
        return _LABELS.get(value.value, value.value)
    return str(value)


def _log_task_update(db: Session, user: User, task: Task, before: dict) -> None:
    """Record what actually changed, with old and new values."""
    changed = {f: [before[f], getattr(task, f)] for f in before if before[f] != getattr(task, f)}
    if not changed:
        return
    details = {f: [_readable(db, f, old), _readable(db, f, new)] for f, (old, new) in changed.items()}
    if set(changed) == {"status"}:
        action = "task.status_changed"
        summary = f'moved "{task.title}" from {details["status"][0]} to {details["status"][1]}'
    elif set(changed) == {"assignee_id"}:
        action = "task.assigned"
        summary = (f'unassigned "{task.title}"' if task.assignee_id is None
                   else f'assigned "{task.title}" to {details["assignee_id"][1]}')
    else:
        action = "task.updated"
        names = {"assignee_id": "assignee", "due_date": "due date"}
        summary = f'updated "{task.title}": ' + ", ".join(names.get(f, f) for f in changed)
    activity.record(db, user, action, summary, entity_type="task", entity_id=task.id,
                    project_id=task.project_id, task_id=task.id, details=details)


# ---- commands ----------------------------------------------------------------

def create_task(db: Session, user: User, project_id: int, data: TaskCreate) -> Task:
    project = load_visible_project(db, user, project_id)
    authorize(user, "task:create", project, db)

    _ensure_assignee_is_member(db, project.id, data.assignee_id)
    if data.due_date and data.due_date < date.today():
        raise BusinessRuleError("Due date cannot be in the past",
                                details=[{"field": "due_date", "message": "Must be today or later"}])

    task = Task(project_id=project.id, created_by=user.id, **data.model_dump())
    if task.status == TaskStatus.COMPLETED:
        authorize(user, "task:complete", task, db)

    db.add(task)
    db.flush()                                   # get task.id for the log
    activity.record(db, user, "task.created", f'created task "{task.title}"',
                    entity_type="task", entity_id=task.id, project_id=project.id, task_id=task.id)
    db.commit()
    db.refresh(task)
    logger.info("User %s created task %s in project %s", user.id, task.id, project.id)
    return task


def update_task(db: Session, user: User, task_id: int, data: TaskUpdate) -> tuple[Task, set[str]]:
    """Returns the task and the set of fields whose value actually changed."""
    task = get_task_or_404(db, task_id)
    authorize(user, "task:update", task, db)  # checked against the task as it is now

    changes = data.model_dump(exclude_unset=True)
    if "assignee_id" in changes:
        _ensure_assignee_is_member(db, task.project_id, changes["assignee_id"])

    before = {field: getattr(task, field) for field in changes}
    for field, value in changes.items():
        setattr(task, field, value)

    # The completion policy is checked against the task *after* the changes,
    # so "assign someone + mark completed" in one request works, and a completed
    # task can't have its required information removed.
    if changes and task.status == TaskStatus.COMPLETED:
        try:
            authorize(user, "task:complete", task, db)
        except PermissionDeniedError:
            db.rollback()  # undo the in-memory changes
            raise

    changed = {f for f in before if before[f] != getattr(task, f)}
    if "due_date" in changed:
        task.due_reminder_sent_at = None          # new deadline -> a new reminder is due
    _log_task_update(db, user, task, before)
    db.commit()
    db.refresh(task)
    return task, changed


def delete_task(db: Session, user: User, task_id: int) -> tuple[int, str]:
    task = get_task_or_404(db, task_id)
    authorize(user, "task:view", task, db)
    authorize(user, "task:delete", task, db)
    activity.record(db, user, "task.deleted", f'deleted task "{task.title}"',
                    entity_type="task", entity_id=task.id, project_id=task.project_id, task_id=task.id)
    from app.services import attachment_service  # local import: avoids a circular import
    files = attachment_service.stored_names_for(db, task_id=task.id)
    db.delete(task)                               # attachment rows go via ON DELETE CASCADE
    db.commit()
    attachment_service.remove_files(files)        # then the files on disk
    logger.info("User %s deleted task %s", user.id, task_id)
    return task.project_id, task.title
