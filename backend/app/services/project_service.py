"""
Project and membership business logic.

Notice the pattern in every function that changes or reads one project:
    1. load the resource
    2. authorize(user, action, resource)   <- one line, all rules live in PBAC
    3. do the work
"""
import logging

from sqlalchemy import case, func, select, update
from sqlalchemy.orm import Session

from app.authorization.engine import authorize, can
from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError
from app.models import Project, ProjectMember, Task, TaskStatus, User
from app.schemas.project import MemberAdd, ProjectCreate, ProjectUpdate
from app.services import activity_service as activity
from app.services.pagination import paginate

logger = logging.getLogger(__name__)


# ---- helpers -----------------------------------------------------------------

def get_project_or_404(db: Session, project_id: int) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise NotFoundError("Project not found")
    return project


def load_visible_project(db: Session, user: User, project_id: int) -> Project:
    project = get_project_or_404(db, project_id)
    authorize(user, "project:view", project, db)
    return project


def project_permissions(db: Session, user: User, project: Project) -> dict:
    return {
        "can_update": can(user, "project:update", project, db),
        "can_delete": can(user, "project:delete", project, db),
        "can_manage_members": can(user, "project:manage_members", project, db),
        "can_create_task": can(user, "task:create", project, db),
    }


def _counts_for(db: Session, project_ids: list[int]) -> tuple[dict, dict]:
    """Member and task counts for many projects in two queries (avoids N+1)."""
    if not project_ids:
        return {}, {}
    members = dict(db.execute(
        select(ProjectMember.project_id, func.count())
        .where(ProjectMember.project_id.in_(project_ids))
        .group_by(ProjectMember.project_id)
    ).all())

    def status_count(s):
        return func.sum(case((Task.status == s, 1), else_=0))

    tasks = {}
    for pid, total, todo, prog, done in db.execute(
        select(Task.project_id, func.count(), status_count(TaskStatus.TODO),
               status_count(TaskStatus.IN_PROGRESS), status_count(TaskStatus.COMPLETED))
        .where(Task.project_id.in_(project_ids))
        .group_by(Task.project_id)
    ).all():
        tasks[pid] = {"total": total, "todo": todo or 0, "in_progress": prog or 0, "completed": done or 0}
    return members, tasks


def to_out(db: Session, user: User, projects: list[Project], with_permissions: bool = False) -> list[dict]:
    members, tasks = _counts_for(db, [p.id for p in projects])
    result = []
    for p in projects:
        item = {
            "id": p.id, "name": p.name, "description": p.description, "owner": p.owner,
            "created_at": p.created_at, "updated_at": p.updated_at,
            "member_count": members.get(p.id, 0),
            "task_counts": tasks.get(p.id, {}),
        }
        if with_permissions:
            item["permissions"] = project_permissions(db, user, p)
        result.append(item)
    return result


# ---- projects ----------------------------------------------------------------

def list_projects(db: Session, user: User, page: int, page_size: int, search: str | None) -> dict:
    # Listing applies the "project:view" policy as a query filter:
    # only projects the user is a member of are ever selected.
    stmt = (
        select(Project)
        .join(ProjectMember, ProjectMember.project_id == Project.id)
        .where(ProjectMember.user_id == user.id)
        .order_by(Project.updated_at.desc())
    )
    if search:
        stmt = stmt.where(Project.name.ilike(f"%{search.strip()}%"))
    result = paginate(db, stmt, page, page_size)
    result["items"] = to_out(db, user, result["items"], with_permissions=True)
    return result


def create_project(db: Session, user: User, data: ProjectCreate) -> Project:
    project = Project(name=data.name, description=data.description, owner_id=user.id)
    db.add(project)
    db.flush()  # get project.id before commit
    # The owner is automatically a member, so membership checks stay uniform
    db.add(ProjectMember(project_id=project.id, user_id=user.id))
    activity.record(db, user, "project.created", f'created project "{project.name}"',
                    entity_type="project", entity_id=project.id, project_id=project.id)
    db.commit()
    db.refresh(project)
    logger.info("User %s created project %s", user.id, project.id)
    return project


def update_project(db: Session, user: User, project_id: int, data: ProjectUpdate) -> Project:
    project = load_visible_project(db, user, project_id)
    authorize(user, "project:update", project, db)
    changes = {}
    for field, value in data.model_dump(exclude_unset=True).items():
        if getattr(project, field) != value:
            changes[field] = [getattr(project, field), value]
            setattr(project, field, value)
    if changes:
        activity.record(db, user, "project.updated", f"updated the project's {' and '.join(changes)}",
                        entity_type="project", entity_id=project.id, project_id=project.id, details=changes)
    db.commit()
    db.refresh(project)
    return project


def delete_project(db: Session, user: User, project_id: int) -> None:
    project = load_visible_project(db, user, project_id)
    authorize(user, "project:delete", project, db)
    # Kept after deletion: project_id becomes NULL, the summary keeps the name
    activity.record(db, user, "project.deleted", f'deleted project "{project.name}"',
                    entity_type="project", entity_id=project.id, project_id=project.id)
    db.flush()
    from app.services import attachment_service  # local import: avoids a circular import
    files = attachment_service.stored_names_for(db, project_id=project.id)
    db.delete(project)  # members, tasks and attachment rows are removed by ON DELETE CASCADE
    db.commit()
    attachment_service.remove_files(files)
    logger.info("User %s deleted project %s", user.id, project_id)


# ---- members -----------------------------------------------------------------

def list_members(db: Session, user: User, project_id: int) -> list[dict]:
    project = load_visible_project(db, user, project_id)
    rows = db.scalars(
        select(ProjectMember).where(ProjectMember.project_id == project.id).order_by(ProjectMember.joined_at)
    ).all()
    return [{"user": m.user, "joined_at": m.joined_at, "is_owner": m.user_id == project.owner_id} for m in rows]


def add_member(db: Session, user: User, project_id: int, data: MemberAdd) -> dict:
    project = load_visible_project(db, user, project_id)
    authorize(user, "project:manage_members", project, db)

    target = db.get(User, data.user_id) if data.user_id else db.scalar(select(User).where(User.email == data.email))
    if target is None:
        raise NotFoundError("No registered user found with those details")

    exists = db.scalar(select(ProjectMember.id).where(
        ProjectMember.project_id == project.id, ProjectMember.user_id == target.id))
    if exists:
        raise ConflictError(f"{target.name} is already a member of this project")

    member = ProjectMember(project_id=project.id, user_id=target.id)
    db.add(member)
    activity.record(db, user, "member.added", f"added {target.name} to the project",
                    entity_type="member", entity_id=target.id, project_id=project.id)
    db.commit()
    db.refresh(member)
    return {"user": target, "joined_at": member.joined_at, "is_owner": False}


def remove_member(db: Session, user: User, project_id: int, member_user_id: int) -> None:
    project = load_visible_project(db, user, project_id)
    authorize(user, "project:manage_members", project, db)

    if member_user_id == project.owner_id:
        raise BusinessRuleError("The project owner cannot be removed from the project")

    member = db.scalar(select(ProjectMember).where(
        ProjectMember.project_id == project.id, ProjectMember.user_id == member_user_id))
    if member is None:
        raise NotFoundError("This user is not a member of the project")

    # A non-member cannot keep tasks in this project, so unassign them
    unassigned = db.execute(
        update(Task)
        .where(Task.project_id == project.id, Task.assignee_id == member_user_id)
        .values(assignee_id=None)
    ).rowcount
    activity.record(db, user, "member.removed", f"removed {member.user.name} from the project",
                    entity_type="member", entity_id=member_user_id, project_id=project.id,
                    details={"tasks_unassigned": unassigned})
    db.delete(member)
    db.commit()
