from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel

from app.core.deps import CurrentUser, DbSession
from app.models import TaskPriority, TaskStatus
from app.schemas.common import ApiResponse, ok
from app.services import dashboard_service

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


class MyTask(BaseModel):
    id: int
    title: str
    status: TaskStatus
    priority: TaskPriority
    due_date: date | None
    project_id: int
    project_name: str


class DashboardStats(BaseModel):
    total_projects: int
    owned_projects: int
    active_projects: int
    total_tasks: int
    completed_tasks: int
    pending_tasks: int
    todo_tasks: int
    in_progress_tasks: int
    overdue_tasks: int
    assigned_to_me: int
    completion_rate: float
    my_open_tasks: list[MyTask]


@router.get("/stats", response_model=ApiResponse[DashboardStats])
def stats(current_user: CurrentUser, db: DbSession):
    return ok(dashboard_service.get_stats(db, current_user))
