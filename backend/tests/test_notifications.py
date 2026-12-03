from datetime import UTC, date, datetime, timedelta

import pytest

from app.core.config import settings
from app.jobs.scheduler import cleanup_expired_tokens, send_due_reminders
from app.models import RefreshToken, RevokedToken, Task


@pytest.fixture()
def outbox(monkeypatch):
    """Capture emails instead of sending them."""
    sent = []
    monkeypatch.setattr("app.notifications.service.send_email",
                        lambda to, subject, text, html=None: sent.append({"to": to, "subject": subject, "text": text}))
    return sent


def test_assigning_a_task_emails_the_assignee(client, project, owner, member, outbox, create_task):
    task = create_task(project, owner, title="Fix bug", assignee_id=member.id)
    assert [(m["to"], m["subject"]) for m in outbox] == [(member.email, 'Owner assigned you "Fix bug"')]
    assert f"/tasks/{task['id']}" in outbox[0]["text"]


def test_no_email_when_assigning_yourself_or_nothing_changes(client, project, owner, member, outbox, create_task):
    task = create_task(project, owner, assignee_id=owner.id)
    assert outbox == []
    client.patch(f"/api/tasks/{task['id']}", json={"assignee_id": member.id}, headers=owner.headers)
    assert len(outbox) == 1
    client.patch(f"/api/tasks/{task['id']}", json={"assignee_id": member.id}, headers=owner.headers)  # same again
    assert len(outbox) == 1


def test_completion_emails_the_creator(client, project, owner, member, outbox, create_task):
    due = (date.today() + timedelta(days=5)).isoformat()
    task = create_task(project, owner, title="Ship it", description="d", due_date=due, assignee_id=member.id)
    outbox.clear()
    client.patch(f"/api/tasks/{task['id']}", json={"status": "completed"}, headers=member.headers)
    assert [(m["to"], m["subject"]) for m in outbox] == [(owner.email, '"Ship it" was completed')]


def test_adding_a_member_emails_them(client, owner, outsider, outbox):
    pid = client.post("/api/projects", json={"name": "New One"}, headers=owner.headers).json()["data"]["id"]
    client.post(f"/api/projects/{pid}/members", json={"email": outsider.email}, headers=owner.headers)
    assert [(m["to"], m["subject"]) for m in outbox] == [(outsider.email, "You were added to New One")]


def test_due_reminder_job_sends_once_and_resets_on_new_date(client, db, project, owner, member, outbox, create_task):
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    later = (date.today() + timedelta(days=10)).isoformat()
    task = create_task(project, owner, title="Due soon", due_date=tomorrow, assignee_id=member.id)
    create_task(project, owner, title="Not soon", due_date=later, assignee_id=member.id)
    create_task(project, owner, title="Unassigned", due_date=tomorrow)
    outbox.clear()

    assert send_due_reminders(db) == 1
    assert outbox[0]["to"] == member.email and "Due soon" in outbox[0]["subject"]
    assert send_due_reminders(db) == 0                       # not sent twice

    client.patch(f"/api/tasks/{task['id']}", json={"due_date": date.today().isoformat()}, headers=owner.headers)
    db.expire_all()
    assert send_due_reminders(db) == 1                       # new deadline, new reminder


def test_cleanup_job_removes_only_expired_tokens(db, owner):
    past, future = datetime.now(UTC) - timedelta(days=1), datetime.now(UTC) + timedelta(days=1)
    db.add_all([
        RevokedToken(jti="old", expires_at=past), RevokedToken(jti="new", expires_at=future),
        RefreshToken(jti="r-old", family_id="f", user_id=owner.id, expires_at=past),
    ])
    db.commit()
    assert cleanup_expired_tokens(db) == 2
    assert {t.jti for t in db.query(RevokedToken).all()} == {"new"}
    assert db.query(RefreshToken).filter(RefreshToken.jti == "r-old").count() == 0
    assert db.query(Task).count() == 0   # untouched


def test_real_smtp_delivery(monkeypatch):
    """Send through an actual SMTP server (aiosmtpd) to prove the SMTP path works."""
    from aiosmtpd.controller import Controller
    from aiosmtpd.handlers import Message

    received = []

    class Collect(Message):
        def handle_message(self, message):
            received.append(message)

    server = Controller(Collect(), hostname="127.0.0.1", port=8789)
    server.start()
    try:
        monkeypatch.setattr(settings, "SMTP_HOST", "127.0.0.1")
        monkeypatch.setattr(settings, "SMTP_PORT", 8789)
        monkeypatch.setattr(settings, "SMTP_TLS", False)
        from app.notifications.email import send_email
        assert send_email("sami@arth.dev", "Hello", "plain body", "<b>html body</b>") is True
    finally:
        server.stop()
    assert received[0]["To"] == "sami@arth.dev" and received[0]["Subject"] == "Hello"
    assert received[0].is_multipart()      # text + HTML versions
