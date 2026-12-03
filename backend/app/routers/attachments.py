from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, File, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.core.deps import CurrentUser, DbSession
from app.realtime.manager import event, manager
from app.schemas.common import ApiResponse, ok
from app.schemas.user import UserBrief
from app.services import attachment_service as svc

router = APIRouter(tags=["Attachments"])


class AttachmentOut(BaseModel):
    id: int
    task_id: int
    filename: str
    content_type: str
    size_bytes: int
    created_at: datetime
    uploader: UserBrief | None
    can_delete: bool


@router.get("/api/tasks/{task_id}/attachments", response_model=ApiResponse[list[AttachmentOut]])
def list_attachments(task_id: int, current_user: CurrentUser, db: DbSession):
    return ok([svc.to_out(db, current_user, a) for a in svc.list_for_task(db, current_user, task_id)])


@router.post("/api/tasks/{task_id}/attachments", status_code=status.HTTP_201_CREATED,
             response_model=ApiResponse[AttachmentOut])
async def upload_attachment(task_id: int, current_user: CurrentUser, db: DbSession, background: BackgroundTasks,
                            file: UploadFile = File(...)):  # noqa: B008  (FastAPI's standard form-field syntax)
    a = await svc.upload(db, current_user, task_id, file)
    background.add_task(manager.broadcast, a.task.project_id, event(
        "attachment.added", a.task.project_id, current_user, f'attached "{a.original_name}"', task_id=task_id))
    return ok(svc.to_out(db, current_user, a), "File uploaded")


@router.get("/api/attachments/{attachment_id}/download", response_class=FileResponse)
def download_attachment(attachment_id: int, current_user: CurrentUser, db: DbSession):
    a, path = svc.get_for_download(db, current_user, attachment_id)
    # FileResponse with a filename sets Content-Disposition: attachment, so the
    # browser downloads it instead of rendering it
    return FileResponse(path, media_type=a.content_type, filename=a.original_name,
                        headers={"X-Content-Type-Options": "nosniff"})


@router.delete("/api/attachments/{attachment_id}", response_model=ApiResponse[None])
def delete_attachment(attachment_id: int, current_user: CurrentUser, db: DbSession, background: BackgroundTasks):
    a = svc.delete(db, current_user, attachment_id)
    background.add_task(manager.broadcast, a.task.project_id, event(
        "attachment.removed", a.task.project_id, current_user, f'removed "{a.original_name}"', task_id=a.task_id))
    return ok(None, "Attachment deleted")
