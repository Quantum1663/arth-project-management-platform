from datetime import datetime

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict

from app.core.deps import CurrentUser, DbSession
from app.schemas.common import ApiResponse, Page, ok
from app.services import activity_service

router = APIRouter(tags=["Activity"])


class ActivityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    action: str
    summary: str
    actor_id: int | None
    actor_name: str | None
    entity_type: str
    entity_id: int | None
    project_id: int | None
    task_id: int | None
    details: dict | None
    created_at: datetime


def _page(result: dict) -> dict:
    result["items"] = [ActivityOut.model_validate(a) for a in result["items"]]
    return result


@router.get("/api/projects/{project_id}/activity", response_model=ApiResponse[Page[ActivityOut]])
def project_activity(project_id: int, current_user: CurrentUser, db: DbSession,
                     page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100)):
    return ok(_page(activity_service.list_for_project(db, current_user, project_id, page, page_size)))


@router.get("/api/tasks/{task_id}/activity", response_model=ApiResponse[Page[ActivityOut]])
def task_activity(task_id: int, current_user: CurrentUser, db: DbSession,
                  page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100)):
    return ok(_page(activity_service.list_for_task(db, current_user, task_id, page, page_size)))


@router.get("/api/activity/me", response_model=ApiResponse[Page[ActivityOut]])
def my_activity(current_user: CurrentUser, db: DbSession,
                page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100)):
    """Your own audit trail, including sign-ins and sign-outs."""
    return ok(_page(activity_service.list_for_user(db, current_user, page, page_size)))
