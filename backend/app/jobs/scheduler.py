"""
Scheduled background jobs.

A small asyncio loop started with the app (see main.py lifespan). Every
JOB_INTERVAL_MINUTES it runs:
  1. due-date reminders: email assignees of unfinished tasks due within 24 h,
     once per task (due_reminder_sent_at remembers it)
  2. token cleanup: delete revoked/refresh token rows that have expired

The jobs are plain functions taking a DB session, so tests call them directly.
The blocking DB/SMTP work runs in a worker thread (asyncio.to_thread) so the
event loop serving requests is never blocked.

Production note: with several backend instances every instance would run this
loop. Then you'd use a dedicated worker (Celery beat, APScheduler with a lock,
or a cron container) so each job runs exactly once.
"""
import asyncio
import logging
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.connection import SessionLocal
from app.models import Project, RefreshToken, RevokedToken, Task, TaskStatus, User
from app.notifications import service as notify

logger = logging.getLogger("app.jobs")


def send_due_reminders(db: Session) -> int:
    tomorrow = date.today() + timedelta(days=1)
    rows = db.execute(
        select(Task, User, Project)
        .join(User, User.id == Task.assignee_id)
        .join(Project, Project.id == Task.project_id)
        .where(
            Task.status != TaskStatus.COMPLETED,
            Task.due_date.is_not(None),
            Task.due_date <= tomorrow,
            Task.due_date >= date.today(),
            Task.due_reminder_sent_at.is_(None),
        )
    ).all()
    for task, user, project in rows:
        notify.due_reminder(user.email, user.name, task.id, task.title, project.name,
                            task.due_date.strftime("%d %b %Y"))
        task.due_reminder_sent_at = datetime.now(UTC)
    db.commit()
    return len(rows)


def cleanup_expired_tokens(db: Session) -> int:
    now = datetime.now(UTC)
    removed = db.execute(delete(RevokedToken).where(RevokedToken.expires_at < now)).rowcount
    removed += db.execute(delete(RefreshToken).where(RefreshToken.expires_at < now)).rowcount
    db.commit()
    return removed


def run_all_jobs() -> None:
    with SessionLocal() as db:
        reminders = send_due_reminders(db)
        cleaned = cleanup_expired_tokens(db)
    logger.info("Jobs finished: %s reminders sent, %s expired tokens removed", reminders, cleaned)


async def scheduler_loop() -> None:
    logger.info("Background job scheduler started (every %s min)", settings.JOB_INTERVAL_MINUTES)
    while True:
        try:
            await asyncio.to_thread(run_all_jobs)
        except Exception:
            logger.exception("Background jobs failed; will retry next interval")
        await asyncio.sleep(settings.JOB_INTERVAL_MINUTES * 60)
