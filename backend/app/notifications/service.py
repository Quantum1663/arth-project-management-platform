"""
Notification emails.

Each function receives plain values (names, emails, titles) captured when the
event happened, not database objects. Background tasks run after the request's
database session is closed, so they must not depend on it.
"""
from html import escape

from app.core.config import settings
from app.notifications.email import send_email


def _html(heading: str, body: str, link: str, link_text: str) -> str:
    return f"""<div style="font-family:Arial,sans-serif;max-width:520px;margin:auto;color:#0f172a">
  <h2 style="color:#4f46e5;margin-bottom:4px">ARTH Projects</h2>
  <h3 style="margin-top:16px">{escape(heading)}</h3>
  <p style="line-height:1.5">{body}</p>
  <p><a href="{link}" style="background:#4f46e5;color:#fff;padding:10px 16px;border-radius:8px;
     text-decoration:none;display:inline-block">{escape(link_text)}</a></p>
  <p style="color:#94a3b8;font-size:12px">You received this because of activity in a project you belong to.</p>
</div>"""


def task_url(task_id: int) -> str:
    return f"{settings.APP_URL}/tasks/{task_id}"


def task_assigned(to_email: str, to_name: str, actor: str, task_id: int, title: str, project: str) -> None:
    link = task_url(task_id)
    send_email(
        to_email,
        f'{actor} assigned you "{title}"',
        f'Hi {to_name},\n\n{actor} assigned you the task "{title}" in {project}.\n\nOpen it: {link}\n',
        _html("A task was assigned to you",
              f"<b>{escape(actor)}</b> assigned you <b>{escape(title)}</b> in {escape(project)}.",
              link, "Open task"),
    )


def task_completed(to_email: str, to_name: str, actor: str, task_id: int, title: str, project: str) -> None:
    link = task_url(task_id)
    send_email(
        to_email,
        f'"{title}" was completed',
        f'Hi {to_name},\n\n{actor} marked "{title}" in {project} as Completed.\n\nOpen it: {link}\n',
        _html("Your task was completed",
              f"<b>{escape(actor)}</b> marked <b>{escape(title)}</b> in {escape(project)} as Completed.",
              link, "View task"),
    )


def added_to_project(to_email: str, to_name: str, actor: str, project_id: int, project: str) -> None:
    link = f"{settings.APP_URL}/projects/{project_id}"
    send_email(
        to_email,
        f"You were added to {project}",
        f"Hi {to_name},\n\n{actor} added you to the project {project}.\n\nOpen it: {link}\n",
        _html("You joined a project",
              f"<b>{escape(actor)}</b> added you to <b>{escape(project)}</b>.", link, "Open project"),
    )


def due_reminder(to_email: str, to_name: str, task_id: int, title: str, project: str, due: str) -> None:
    link = task_url(task_id)
    send_email(
        to_email,
        f'Reminder: "{title}" is due {due}',
        f'Hi {to_name},\n\n"{title}" in {project} is due on {due} and is not completed yet.\n\nOpen it: {link}\n',
        _html("A task is due soon",
              f"<b>{escape(title)}</b> in {escape(project)} is due on <b>{escape(due)}</b>.",
              link, "Open task"),
    )
