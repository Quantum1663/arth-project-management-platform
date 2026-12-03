from fastapi import APIRouter, BackgroundTasks, Query, status

from app.core.deps import CurrentUser, DbSession
from app.models import TaskPriority, TaskStatus
from app.realtime.manager import event, manager
from app.schemas.common import ApiResponse, Page, ok
from app.schemas.task import SortOrder, TaskCreate, TaskOut, TaskSortField, TaskUpdate
from app.services import task_service as svc

_STATUS = {"todo": "Todo", "in_progress": "In Progress", "completed": "Completed"}

router = APIRouter(tags=["Tasks"])


@router.get("/api/projects/{project_id}/tasks", response_model=ApiResponse[Page[TaskOut]])
def list_tasks(
    project_id: int,
    current_user: CurrentUser,
    db: DbSession,
    search: str | None = Query(None, max_length=100, description="Matches title or description"),
    status: TaskStatus | None = None,
    priority: TaskPriority | None = None,
    assignee_id: int | None = None,
    sort_by: TaskSortField = TaskSortField.created_at,
    order: SortOrder = SortOrder.desc,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
):
    return ok(svc.list_tasks(
        db, current_user, project_id, search=search, status=status, priority=priority,
        assignee_id=assignee_id, sort_by=sort_by, order=order, page=page, page_size=page_size,
    ))


@router.post("/api/projects/{project_id}/tasks", status_code=status.HTTP_201_CREATED,
             response_model=ApiResponse[TaskOut])
def create_task(project_id: int, data: TaskCreate, current_user: CurrentUser, db: DbSession,
                background: BackgroundTasks):
    task = svc.create_task(db, current_user, project_id, data)
    background.add_task(manager.broadcast, task.project_id, event(
        "task.created", task.project_id, current_user, f'created "{task.title}"', task_id=task.id))
    return ok(svc.to_out(db, current_user, task), "Task created")


@router.get("/api/tasks/{task_id}", response_model=ApiResponse[TaskOut])
def get_task(task_id: int, current_user: CurrentUser, db: DbSession):
    task = svc.get_task(db, current_user, task_id)
    return ok(svc.to_out(db, current_user, task))


@router.patch("/api/tasks/{task_id}", response_model=ApiResponse[TaskOut])
def update_task(task_id: int, data: TaskUpdate, current_user: CurrentUser, db: DbSession,
                background: BackgroundTasks):
    task = svc.update_task(db, current_user, task_id, data)
    changed = data.model_fields_set
    summary = (f'moved "{task.title}" to {_STATUS[task.status.value]}' if changed == {"status"}
               else f'updated "{task.title}"')
    background.add_task(manager.broadcast, task.project_id, event(
        "task.updated", task.project_id, current_user, summary, task_id=task.id))
    return ok(svc.to_out(db, current_user, task), "Task updated")


@router.delete("/api/tasks/{task_id}", response_model=ApiResponse[None])
def delete_task(task_id: int, current_user: CurrentUser, db: DbSession, background: BackgroundTasks):
    project_id, title = svc.delete_task(db, current_user, task_id)
    background.add_task(manager.broadcast, project_id, event(
        "task.deleted", project_id, current_user, f'deleted "{title}"', task_id=task_id))
    return ok(None, "Task deleted")
