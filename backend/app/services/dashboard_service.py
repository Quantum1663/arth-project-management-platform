"""Dashboard statistics, scoped to projects the user is a member of."""
from datetime import date

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models import Project, ProjectMember, Task, TaskStatus, User


def get_stats(db: Session, user: User) -> dict:
    my_project_ids = select(ProjectMember.project_id).where(ProjectMember.user_id == user.id)

    total_projects = db.scalar(select(func.count()).select_from(my_project_ids.subquery())) or 0
    owned_projects = db.scalar(select(func.count(Project.id)).where(Project.owner_id == user.id)) or 0

    def count_if(cond):
        return func.coalesce(func.sum(case((cond, 1), else_=0)), 0)

    open_task = Task.status != TaskStatus.COMPLETED
    row = db.execute(
        select(
            func.count(Task.id),
            count_if(Task.status == TaskStatus.COMPLETED),
            count_if(Task.status == TaskStatus.TODO),
            count_if(Task.status == TaskStatus.IN_PROGRESS),
            count_if(open_task & (Task.due_date < date.today())),
            count_if(open_task & (Task.assignee_id == user.id)),
        ).where(Task.project_id.in_(my_project_ids))
    ).one()
    total, completed, todo, in_progress, overdue, assigned_to_me = row

    # "Active" = a project that still has at least one unfinished task
    active_projects = db.scalar(
        select(func.count(func.distinct(Task.project_id)))
        .where(Task.project_id.in_(my_project_ids), open_task)
    ) or 0

    my_open_tasks = db.scalars(
        select(Task)
        .where(Task.assignee_id == user.id, open_task, Task.project_id.in_(my_project_ids))
        .order_by(Task.due_date.asc().nulls_last(), Task.created_at.desc())
        .limit(5)
    ).all()

    return {
        "total_projects": total_projects,
        "owned_projects": owned_projects,
        "active_projects": active_projects,
        "total_tasks": total,
        "completed_tasks": completed,
        "pending_tasks": todo + in_progress,
        "todo_tasks": todo,
        "in_progress_tasks": in_progress,
        "overdue_tasks": overdue,
        "assigned_to_me": assigned_to_me,
        "completion_rate": round(completed / total * 100, 1) if total else 0.0,
        "my_open_tasks": [
            {"id": t.id, "title": t.title, "status": t.status, "priority": t.priority,
             "due_date": t.due_date, "project_id": t.project_id, "project_name": t.project.name}
            for t in my_open_tasks
        ],
    }
