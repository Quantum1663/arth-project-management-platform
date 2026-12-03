# Importing every model here registers them on Base.metadata,
# which Alembic reads to generate migrations.
from app.models.activity_log import ActivityLog
from app.models.attachment import Attachment
from app.models.project import Project
from app.models.project_member import ProjectMember
from app.models.refresh_token import RefreshToken
from app.models.revoked_token import RevokedToken
from app.models.task import Task, TaskPriority, TaskStatus
from app.models.user import User

__all__ = [
    "User", "Project", "ProjectMember", "Task", "TaskStatus", "TaskPriority",
    "RevokedToken", "RefreshToken", "ActivityLog", "Attachment",
]
