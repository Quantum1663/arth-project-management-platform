from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class ActivityLog(Base):
    """Append-only record of who did what, and when.

    Serves two purposes:
    - Activity timeline: the feed shown on project and task pages.
    - Audit log: a permanent trail that survives deletions. That is why
      project_id uses SET NULL, task_id has no foreign key, and the actor's
      name and a readable summary are copied in at write time.
    Rows are never updated or deleted by the application.
    """

    __tablename__ = "activity_logs"
    __table_args__ = (
        # Feeds are always "newest first for one project" or "for one task"
        Index("ix_activity_project_created", "project_id", "created_at"),
        Index("ix_activity_task_created", "task_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    actor_name: Mapped[str | None] = mapped_column(String(100))
    action: Mapped[str] = mapped_column(String(50), nullable=False)          # e.g. "task.status_changed"
    entity_type: Mapped[str] = mapped_column(String(20), nullable=False)     # project | task | member | auth
    entity_id: Mapped[int | None] = mapped_column()
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id", ondelete="SET NULL"))
    task_id: Mapped[int | None] = mapped_column()
    summary: Mapped[str] = mapped_column(String(300), nullable=False)        # human-readable sentence
    details: Mapped[dict | None] = mapped_column(JSON)                       # e.g. {"status": ["todo", "completed"]}
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True, nullable=False
    )
