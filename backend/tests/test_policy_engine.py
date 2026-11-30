"""Unit tests for the PBAC engine itself (no HTTP involved)."""
from types import SimpleNamespace

import pytest

from app.authorization.engine import PolicyConfigError, PolicyEngine
from app.models import Task, TaskStatus

USER = SimpleNamespace(id=1)


def test_unknown_condition_fails_at_startup():
    with pytest.raises(PolicyConfigError):
        PolicyEngine({"task:delete": {"rule": "is_admin"}})


def test_invalid_operator_fails_at_startup():
    with pytest.raises(PolicyConfigError):
        PolicyEngine({"task:delete": {"rule": {"xor": ["is_task_creator"]}}})


def test_unlisted_action_is_denied_by_default(db):
    engine = PolicyEngine({})
    assert engine.is_allowed(USER, "task:delete", Task(), db) is False


def test_any_of_all_of_and_not(db):
    engine = PolicyEngine({
        "a": {"rule": {"any_of": ["is_task_creator", "is_task_assignee"]}},
        "b": {"rule": {"all_of": ["is_task_creator", "is_task_assignee"]}},
        "c": {"rule": {"not": "task_status_is_todo"}},
    })
    task = Task(created_by=1, assignee_id=2, status=TaskStatus.TODO)
    assert engine.is_allowed(USER, "a", task, db) is True   # creator OR assignee
    assert engine.is_allowed(USER, "b", task, db) is False  # creator AND assignee
    assert engine.is_allowed(USER, "c", task, db) is False  # NOT todo


def test_required_fields_come_from_settings(db):
    engine = PolicyEngine(
        {"task:complete": {"rule": "task_has_required_fields"}},
        {"task_required_fields_for_completion": ["title", "description"]},
    )
    assert engine.is_allowed(USER, "task:complete", Task(title="x", description="  "), db) is False
    assert engine.is_allowed(USER, "task:complete", Task(title="x", description="done"), db) is True
