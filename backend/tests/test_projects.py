def test_create_project_makes_owner_a_member(client, owner):
    r = client.post("/api/projects", json={"name": "Mobile App"}, headers=owner.headers)
    assert r.status_code == 201
    data = r.json()["data"]
    assert data["owner"]["id"] == owner.id
    assert data["member_count"] == 1
    assert data["permissions"]["can_delete"] is True


def test_project_name_validation(client, owner):
    r = client.post("/api/projects", json={"name": "  "}, headers=owner.headers)
    assert r.status_code == 422


# ---- Policy: project visibility ----

def test_only_members_can_view_project(client, project, member, outsider):
    assert client.get(f"/api/projects/{project}", headers=member.headers).status_code == 200
    r = client.get(f"/api/projects/{project}", headers=outsider.headers)
    assert r.status_code == 403
    assert r.json()["error"]["details"]["action"] == "project:view"


def test_project_list_only_contains_member_projects(client, project, owner, outsider):
    client.post("/api/projects", json={"name": "Outsider Project"}, headers=outsider.headers)
    names = [p["name"] for p in client.get("/api/projects", headers=owner.headers).json()["data"]["items"]]
    assert names == ["Website Revamp"]


def test_project_list_search_and_pagination(client, owner):
    for i in range(12):
        client.post("/api/projects", json={"name": f"Project {i:02d}"}, headers=owner.headers)
    data = client.get("/api/projects?page=2&page_size=5", headers=owner.headers).json()["data"]
    assert (data["total"], data["total_pages"], len(data["items"])) == (12, 3, 5)
    data = client.get("/api/projects?search=project 1", headers=owner.headers).json()["data"]
    assert data["total"] == 2  # "Project 10", "Project 11"


def test_missing_project_returns_404(client, owner):
    assert client.get("/api/projects/9999", headers=owner.headers).status_code == 404


# ---- Policy: project update / delete ----

def test_only_owner_can_update_project(client, project, owner, member):
    r = client.patch(f"/api/projects/{project}", json={"name": "Renamed"}, headers=member.headers)
    assert r.status_code == 403
    r = client.patch(f"/api/projects/{project}", json={"name": "Renamed"}, headers=owner.headers)
    assert r.status_code == 200 and r.json()["data"]["name"] == "Renamed"


def test_only_owner_can_delete_project(client, project, owner, member, create_task):
    create_task(project, member)
    assert client.delete(f"/api/projects/{project}", headers=member.headers).status_code == 403
    assert client.delete(f"/api/projects/{project}", headers=owner.headers).status_code == 200
    assert client.get(f"/api/projects/{project}", headers=owner.headers).status_code == 404


# ---- Members ----

def test_add_member_by_email_and_duplicates(client, project, owner, outsider):
    r = client.post(f"/api/projects/{project}/members", json={"email": outsider.email}, headers=owner.headers)
    assert r.status_code == 201
    r = client.post(f"/api/projects/{project}/members", json={"email": outsider.email}, headers=owner.headers)
    assert r.status_code == 409


def test_add_unknown_user(client, project, owner):
    r = client.post(f"/api/projects/{project}/members", json={"email": "ghost@x.com"}, headers=owner.headers)
    assert r.status_code == 404


def test_members_cannot_manage_members(client, project, member, outsider):
    r = client.post(f"/api/projects/{project}/members", json={"user_id": outsider.id}, headers=member.headers)
    assert r.status_code == 403


def test_owner_cannot_be_removed(client, project, owner):
    r = client.delete(f"/api/projects/{project}/members/{owner.id}", headers=owner.headers)
    assert r.status_code == 422


def test_removing_member_unassigns_their_tasks(client, project, owner, member, create_task):
    task = create_task(project, owner, assignee_id=member.id)
    assert client.delete(f"/api/projects/{project}/members/{member.id}", headers=owner.headers).status_code == 200
    assert client.get(f"/api/tasks/{task['id']}", headers=owner.headers).json()["data"]["assignee"] is None
    assert client.get(f"/api/projects/{project}", headers=member.headers).status_code == 403
