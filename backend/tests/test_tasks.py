from datetime import date, timedelta

TOMORROW = (date.today() + timedelta(days=1)).isoformat()


def complete_task_fields(assignee_id):
    return {"description": "Details", "due_date": TOMORROW, "assignee_id": assignee_id}


# ---- Policy: task creation ----

def test_members_can_create_tasks(client, project, member, create_task):
    task = create_task(project, member, title="Design login page", priority="high")
    assert task["creator"]["id"] == member.id
    assert task["status"] == "todo" and task["priority"] == "high"


def test_non_members_cannot_create_tasks(client, project, outsider):
    r = client.post(f"/api/projects/{project}/tasks", json={"title": "x"}, headers=outsider.headers)
    assert r.status_code == 403


def test_task_validation(client, project, owner, outsider):
    url = f"/api/projects/{project}/tasks"
    assert client.post(url, json={"title": ""}, headers=owner.headers).status_code == 422
    assert client.post(url, json={"title": "x", "status": "done"}, headers=owner.headers).status_code == 422
    past = (date.today() - timedelta(days=1)).isoformat()
    assert client.post(url, json={"title": "x", "due_date": past}, headers=owner.headers).status_code == 422
    # assignee must be a project member
    r = client.post(url, json={"title": "x", "assignee_id": outsider.id}, headers=owner.headers)
    assert r.status_code == 422


# ---- Policy: task update ----

def test_creator_and_assignee_can_update_others_cannot(client, project, owner, member, make_user, create_task):
    third = make_user("third")
    client.post(f"/api/projects/{project}/members", json={"user_id": third.id}, headers=owner.headers)
    task = create_task(project, member, assignee_id=third.id)
    url = f"/api/tasks/{task['id']}"

    assert client.patch(url, json={"title": "by creator"}, headers=member.headers).status_code == 200
    assert client.patch(url, json={"title": "by assignee"}, headers=third.headers).status_code == 200
    # the project owner is neither creator nor assignee -> denied (PBAC, not "admin role")
    r = client.patch(url, json={"title": "by owner"}, headers=owner.headers)
    assert r.status_code == 403 and r.json()["error"]["details"]["action"] == "task:update"


# ---- Policy: task delete ----

def test_only_owner_can_delete_and_only_todo(client, project, owner, member, create_task):
    task = create_task(project, member)
    url = f"/api/tasks/{task['id']}"
    assert client.delete(url, headers=member.headers).status_code == 403  # creator, but not owner

    client.patch(url, json={"status": "in_progress"}, headers=member.headers)
    assert client.delete(url, headers=owner.headers).status_code == 403  # owner, but not Todo

    client.patch(url, json={"status": "todo"}, headers=member.headers)
    assert client.delete(url, headers=owner.headers).status_code == 200
    assert client.get(url, headers=owner.headers).status_code == 404


# ---- Policy: task completion ----

def test_completion_requires_assignee_and_required_fields(client, project, member, create_task):
    task = create_task(project, member)
    url = f"/api/tasks/{task['id']}"

    r = client.patch(url, json={"status": "completed"}, headers=member.headers)
    assert r.status_code == 403 and r.json()["error"]["details"]["action"] == "task:complete"
    # the failed request must not have changed anything
    assert client.get(url, headers=member.headers).json()["data"]["status"] == "todo"

    # filling in everything in the same request makes it pass
    r = client.patch(url, json={"status": "completed", **complete_task_fields(member.id)}, headers=member.headers)
    assert r.status_code == 200 and r.json()["data"]["status"] == "completed"

    # a completed task cannot lose its required information
    r = client.patch(url, json={"assignee_id": None}, headers=member.headers)
    assert r.status_code == 403


def test_permissions_hint_in_response(client, project, owner, member, create_task):
    task = create_task(project, member)
    perms = client.get(f"/api/tasks/{task['id']}", headers=owner.headers).json()["data"]["permissions"]
    assert perms == {"can_update": False, "can_delete": True, "can_complete": False, "can_attach": True}


# ---- Policy: task visibility ----

def test_outsider_cannot_view_tasks(client, project, member, outsider, create_task):
    task = create_task(project, member)
    assert client.get(f"/api/tasks/{task['id']}", headers=outsider.headers).status_code == 403
    assert client.get(f"/api/projects/{project}/tasks", headers=outsider.headers).status_code == 403


# ---- Search / filter / pagination ----

def test_search_filter_and_paginate(client, project, owner, member, create_task):
    create_task(project, owner, title="Fix login bug", priority="high")
    create_task(project, owner, title="Write docs", description="login section", priority="low")
    create_task(project, owner, title="Deploy", priority="high", status="in_progress")
    for i in range(10):
        create_task(project, owner, title=f"Filler {i}")

    def get(query):
        return client.get(f"/api/projects/{project}/tasks?{query}", headers=member.headers).json()["data"]

    assert get("search=login")["total"] == 2  # matches title or description
    assert get("priority=high")["total"] == 2
    assert get("status=in_progress")["total"] == 1
    assert get("priority=high&status=todo")["total"] == 1  # filters combine
    page = get("page=2&page_size=5")
    assert (page["total"], page["total_pages"], len(page["items"])) == (13, 3, 5)
    titles = [t["title"] for t in get("sort_by=priority&order=desc&page_size=3")["items"]]
    assert set(titles) <= {"Fix login bug", "Deploy", "Filler 9", "Filler 8"} and "Write docs" not in titles


def test_invalid_query_params(client, project, owner):
    assert client.get(f"/api/projects/{project}/tasks?status=done", headers=owner.headers).status_code == 422
    assert client.get(f"/api/projects/{project}/tasks?page_size=1000", headers=owner.headers).status_code == 422
