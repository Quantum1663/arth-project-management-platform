from fastapi import APIRouter, BackgroundTasks, Query, status

from app.core.deps import CurrentUser, DbSession
from app.notifications import service as notify
from app.realtime.manager import event, manager
from app.schemas.common import ApiResponse, Page, ok
from app.schemas.project import (
    MemberAdd,
    MemberOut,
    ProjectCreate,
    ProjectOut,
    ProjectUpdate,
)
from app.services import project_service as svc

router = APIRouter(prefix="/api/projects", tags=["Projects"])


def _one(db, user, project) -> ProjectOut:
    return ProjectOut.model_validate(svc.to_out(db, user, [project], with_permissions=True)[0])


@router.get("", response_model=ApiResponse[Page[ProjectOut]])
def list_projects(
    current_user: CurrentUser,
    db: DbSession,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    search: str | None = Query(None, max_length=100),
):
    return ok(svc.list_projects(db, current_user, page, page_size, search))


@router.post("", status_code=status.HTTP_201_CREATED, response_model=ApiResponse[ProjectOut])
def create_project(data: ProjectCreate, current_user: CurrentUser, db: DbSession):
    project = svc.create_project(db, current_user, data)
    return ok(_one(db, current_user, project), "Project created")


@router.get("/{project_id}", response_model=ApiResponse[ProjectOut])
def get_project(project_id: int, current_user: CurrentUser, db: DbSession):
    project = svc.load_visible_project(db, current_user, project_id)
    return ok(_one(db, current_user, project))


@router.patch("/{project_id}", response_model=ApiResponse[ProjectOut])
def update_project(project_id: int, data: ProjectUpdate, current_user: CurrentUser, db: DbSession,
                   background: BackgroundTasks):
    project = svc.update_project(db, current_user, project_id, data)
    background.add_task(manager.broadcast, project_id, event(
        "project.updated", project_id, current_user, "updated the project details"))
    return ok(_one(db, current_user, project), "Project updated")


@router.delete("/{project_id}", response_model=ApiResponse[None])
def delete_project(project_id: int, current_user: CurrentUser, db: DbSession, background: BackgroundTasks):
    svc.delete_project(db, current_user, project_id)
    background.add_task(manager.broadcast, project_id, event(
        "project.deleted", project_id, current_user, "deleted this project"))
    return ok(None, "Project deleted")


# ---- members ----

@router.get("/{project_id}/members", response_model=ApiResponse[list[MemberOut]])
def list_members(project_id: int, current_user: CurrentUser, db: DbSession):
    return ok(svc.list_members(db, current_user, project_id))


@router.post("/{project_id}/members", status_code=status.HTTP_201_CREATED, response_model=ApiResponse[MemberOut])
def add_member(project_id: int, data: MemberAdd, current_user: CurrentUser, db: DbSession,
               background: BackgroundTasks):
    member = svc.add_member(db, current_user, project_id, data)
    project = svc.get_project_or_404(db, project_id)
    background.add_task(notify.added_to_project, member["user"].email, member["user"].name, current_user.name,
                        project_id, project.name)
    background.add_task(manager.broadcast, project_id, event(
        "member.added", project_id, current_user, f"added {member['user'].name}", user_id=member["user"].id))
    return ok(member, "Member added")


@router.delete("/{project_id}/members/{user_id}", response_model=ApiResponse[None])
def remove_member(project_id: int, user_id: int, current_user: CurrentUser, db: DbSession,
                  background: BackgroundTasks):
    svc.remove_member(db, current_user, project_id, user_id)
    background.add_task(manager.kick_user, project_id, user_id)      # stop their live feed first
    background.add_task(manager.broadcast, project_id, event(
        "member.removed", project_id, current_user, "removed a member", user_id=user_id))
    return ok(None, "Member removed")
