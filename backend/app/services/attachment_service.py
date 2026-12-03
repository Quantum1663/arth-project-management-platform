"""
File attachments on tasks.

Safety measures:
- Size limit, enforced while reading, so a huge upload is never fully held in memory.
- Extension allow-list (no executables or HTML that could run in a browser).
- Files are saved under a random name; the user's filename is only metadata,
  so it can't be used to write outside the upload folder ("../../etc/passwd").
- Downloads are sent as attachments (never rendered inline by the browser).
"""
import logging
import os
import uuid
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authorization.engine import authorize, can
from app.core.config import settings
from app.core.exceptions import BusinessRuleError, NotFoundError, PayloadTooLargeError, UnsupportedMediaError
from app.models import Attachment, Task, User
from app.services import activity_service as activity
from app.services.task_service import get_task_or_404

logger = logging.getLogger(__name__)
CHUNK = 64 * 1024


def upload_dir() -> Path:
    path = Path(settings.UPLOAD_DIR)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _safe_name(filename: str | None) -> str:
    name = os.path.basename((filename or "").replace("\\", "/")).strip()
    return name[:255] or "file"


def to_out(db: Session, user: User, a: Attachment) -> dict:
    return {
        "id": a.id, "task_id": a.task_id, "filename": a.original_name, "content_type": a.content_type,
        "size_bytes": a.size_bytes, "created_at": a.created_at, "uploader": a.uploader,
        "can_delete": can(user, "attachment:delete", a, db),
    }


def list_for_task(db: Session, user: User, task_id: int) -> list[Attachment]:
    task = get_task_or_404(db, task_id)
    authorize(user, "attachment:view", task, db)
    return db.scalars(
        select(Attachment).where(Attachment.task_id == task.id).order_by(Attachment.created_at.desc())
    ).all()


async def upload(db: Session, user: User, task_id: int, file: UploadFile) -> Attachment:
    task = get_task_or_404(db, task_id)
    authorize(user, "attachment:create", task, db)

    name = _safe_name(file.filename)
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext not in settings.allowed_extensions:
        raise UnsupportedMediaError(
            f"Files of type .{ext or '?'} are not allowed",
            details={"allowed": sorted(settings.allowed_extensions)},
        )

    limit = settings.MAX_UPLOAD_MB * 1024 * 1024
    stored_name = f"{uuid.uuid4().hex}.{ext}"
    target = upload_dir() / stored_name
    size = 0
    try:
        with open(target, "wb") as out:
            while chunk := await file.read(CHUNK):
                size += len(chunk)
                if size > limit:
                    raise PayloadTooLargeError(f"File is larger than {settings.MAX_UPLOAD_MB} MB")
                out.write(chunk)
        if size == 0:
            raise BusinessRuleError("The file is empty")
    except Exception:
        target.unlink(missing_ok=True)       # never leave half-written files behind
        raise

    attachment = Attachment(
        task_id=task.id, uploaded_by=user.id, original_name=name, stored_name=stored_name,
        content_type=file.content_type or "application/octet-stream", size_bytes=size,
    )
    db.add(attachment)
    db.flush()
    activity.record(db, user, "attachment.added", f'attached "{name}" to "{task.title}"',
                    entity_type="attachment", entity_id=attachment.id, project_id=task.project_id, task_id=task.id)
    db.commit()
    db.refresh(attachment)
    return attachment


def get_for_download(db: Session, user: User, attachment_id: int) -> tuple[Attachment, Path]:
    a = db.get(Attachment, attachment_id)
    if a is None:
        raise NotFoundError("Attachment not found")
    authorize(user, "attachment:view", a, db)
    path = upload_dir() / a.stored_name
    if not path.exists():
        raise NotFoundError("The file is missing from storage")
    return a, path


def delete(db: Session, user: User, attachment_id: int) -> Attachment:
    a = db.get(Attachment, attachment_id)
    if a is None:
        raise NotFoundError("Attachment not found")
    authorize(user, "attachment:view", a, db)
    authorize(user, "attachment:delete", a, db)
    task: Task = a.task
    activity.record(db, user, "attachment.removed", f'removed "{a.original_name}" from "{task.title}"',
                    entity_type="attachment", entity_id=a.id, project_id=task.project_id, task_id=task.id)
    stored = a.stored_name
    db.delete(a)
    db.commit()
    remove_files([stored])                   # only after the DB change is committed
    return a


def stored_names_for(db: Session, *, task_id: int | None = None, project_id: int | None = None) -> list[str]:
    stmt = select(Attachment.stored_name)
    if task_id is not None:
        stmt = stmt.where(Attachment.task_id == task_id)
    if project_id is not None:
        stmt = stmt.join(Task, Task.id == Attachment.task_id).where(Task.project_id == project_id)
    return list(db.scalars(stmt).all())


def remove_files(stored_names: list[str]) -> None:
    for n in stored_names:
        try:
            (upload_dir() / n).unlink(missing_ok=True)
        except OSError:
            logger.warning("Could not delete attachment file %s", n)
