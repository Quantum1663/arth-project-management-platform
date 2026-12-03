"""
Activity timeline + audit log.

`record()` is called by other services right after a change. It only adds the
row to the current session, it does not commit. So the log entry is saved in
the SAME transaction as the change itself: either both are saved or neither
is. There is never a change without its log entry, or a log entry for a
change that was rolled back.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authorization.engine import authorize
from app.core.cache import mark_project_changed
from app.models import ActivityLog, User
from app.services.pagination import paginate


def record(
    db: Session,
    actor: User | None,
    action: str,
    summary: str,
    *,
    entity_type: str,
    entity_id: int | None = None,
    project_id: int | None = None,
    task_id: int | None = None,
    details: dict | None = None,
) -> None:
    db.add(ActivityLog(
        actor_id=actor.id if actor else None,
        actor_name=actor.name if actor else None,
        action=action,
        summary=summary[:300],
        entity_type=entity_type,
        entity_id=entity_id,
        project_id=project_id,
        task_id=task_id,
        details=details,
    ))
    # Every change in the app passes through here, so this is the single place
    # that tells the cache which members' dashboards are now out of date.
    if project_id is not None:
        mark_project_changed(db, project_id, actor.id if actor else None)


def list_for_project(db: Session, user: User, project_id: int, page: int, page_size: int) -> dict:
    from app.services.project_service import load_visible_project  # avoid circular import

    project = load_visible_project(db, user, project_id)          # project:view policy
    stmt = (
        select(ActivityLog)
        .where(ActivityLog.project_id == project.id)
        .order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc())
    )
    return paginate(db, stmt, page, page_size)


def list_for_task(db: Session, user: User, task_id: int, page: int, page_size: int) -> dict:
    from app.services.task_service import get_task_or_404

    task = get_task_or_404(db, task_id)
    authorize(user, "task:view", task, db)
    stmt = (
        select(ActivityLog)
        .where(ActivityLog.task_id == task.id)
        .order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc())
    )
    return paginate(db, stmt, page, page_size)


def list_for_user(db: Session, user: User, page: int, page_size: int) -> dict:
    """The user's own audit trail: everything they did, including logins."""
    stmt = (
        select(ActivityLog)
        .where(ActivityLog.actor_id == user.id)
        .order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc())
    )
    return paginate(db, stmt, page, page_size)
