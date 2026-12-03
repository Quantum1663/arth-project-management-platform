"""
Integration test: one realistic end-to-end journey through the whole system.

Unlike the focused API tests, this walks through a complete user story with
several users, crossing every layer (HTTP -> routers -> services -> PBAC
engine -> database) and checking that the pieces work together.
In CI it runs against a real PostgreSQL database (TEST_DATABASE_URL).

Run only these with:  pytest -m integration
"""
from datetime import date, timedelta

import pytest

pytestmark = pytest.mark.integration


def test_team_delivers_a_project_end_to_end(client, make_user):
    owner, dev, viewer = make_user("lead"), make_user("dev"), make_user("viewer")
    due = (date.today() + timedelta(days=3)).isoformat()

    # 1. Owner creates a project and builds the team
    r = client.post("/api/projects", json={"name": "Mobile App v2", "description": "Q1 release"}, headers=owner.headers)
    assert r.status_code == 201
    pid = r.json()["data"]["id"]
    for u in (dev, viewer):
        r = client.post(f"/api/projects/{pid}/members", json={"email": u.email}, headers=owner.headers)
        assert r.status_code == 201

    # 2. Everyone on the team can see it; it appears in their project lists
    for u in (owner, dev, viewer):
        names = [p["name"] for p in client.get("/api/projects", headers=u.headers).json()["data"]["items"]]
        assert names == ["Mobile App v2"]

    # 3. Owner creates and assigns work
    r = client.post(f"/api/projects/{pid}/tasks", headers=owner.headers, json={
        "title": "Build login screen", "description": "Email + password", "priority": "high",
        "assignee_id": dev.id, "due_date": due,
    })
    login_task = r.json()["data"]["id"]
    r = client.post(f"/api/projects/{pid}/tasks", headers=owner.headers, json={"title": "Draft release notes"})
    notes_task = r.json()["data"]["id"]

    # 4. The assignee moves the task through the workflow
    for status in ("in_progress", "completed"):
        r = client.patch(f"/api/tasks/{login_task}", json={"status": status}, headers=dev.headers)
        assert r.status_code == 200

    # 5. Policies hold across the journey
    #    - a member who is neither creator nor assignee cannot edit
    assert client.patch(f"/api/tasks/{notes_task}", json={"title": "x"}, headers=viewer.headers).status_code == 403
    #    - an unassigned, incomplete task cannot be completed
    r = client.patch(f"/api/tasks/{notes_task}", json={"status": "completed"}, headers=owner.headers)
    assert r.status_code == 403
    #    - a completed task cannot be deleted, even by the owner
    assert client.delete(f"/api/tasks/{login_task}", headers=owner.headers).status_code == 403

    # 6. Search and filters see the same data
    data = client.get(f"/api/projects/{pid}/tasks?status=completed", headers=viewer.headers).json()["data"]
    assert [t["title"] for t in data["items"]] == ["Build login screen"]
    assert client.get(f"/api/projects/{pid}/tasks?search=release", headers=viewer.headers).json()["data"]["total"] == 1

    # 7. Dashboard numbers reflect the work done
    s = client.get("/api/dashboard/stats", headers=owner.headers).json()["data"]
    assert (s["total_tasks"], s["completed_tasks"], s["pending_tasks"], s["active_projects"]) == (2, 1, 1, 1)

    # 8. Viewer leaves the team and immediately loses access
    assert client.delete(f"/api/projects/{pid}/members/{viewer.id}", headers=owner.headers).status_code == 200
    assert client.get(f"/api/projects/{pid}", headers=viewer.headers).status_code == 403

    # 9. Owner cleans up: deleting the project removes its tasks
    assert client.delete(f"/api/tasks/{notes_task}", headers=owner.headers).status_code == 200
    assert client.delete(f"/api/projects/{pid}", headers=owner.headers).status_code == 200
    assert client.get(f"/api/tasks/{login_task}", headers=dev.headers).status_code == 404

    # 10. Logging out ends the session
    assert client.post("/api/auth/logout", headers=dev.headers).status_code == 200
    assert client.get("/api/auth/me", headers=dev.headers).status_code == 401
