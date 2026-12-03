from datetime import date, timedelta


def feed(client, user, project_id):
    r = client.get(f"/api/projects/{project_id}/activity", headers=user.headers)
    assert r.status_code == 200, r.text
    return r.json()["data"]["items"]


def test_project_timeline_records_changes_newest_first(client, project, owner, member, create_task):
    task = create_task(project, member, title="Write tests")
    client.patch(f"/api/tasks/{task['id']}", json={"status": "in_progress"}, headers=member.headers)
    client.patch(f"/api/tasks/{task['id']}", json={"assignee_id": member.id}, headers=member.headers)

    items = feed(client, owner, project)
    assert [i["action"] for i in items] == [
        "task.assigned", "task.status_changed", "task.created", "member.added", "project.created"
    ]
    assert items[1]["summary"] == 'moved "Write tests" from Todo to In Progress'
    assert items[1]["details"] == {"status": ["Todo", "In Progress"]}
    assert items[1]["actor_name"] == "Member"
    assert items[0]["summary"] == 'assigned "Write tests" to Member'


def test_timeline_respects_project_visibility(client, project, outsider):
    r = client.get(f"/api/projects/{project}/activity", headers=outsider.headers)
    assert r.status_code == 403


def test_rejected_change_leaves_no_log(client, project, member, create_task):
    task = create_task(project, member)
    before = len(feed(client, member, project))
    r = client.patch(f"/api/tasks/{task['id']}", json={"status": "completed"}, headers=member.headers)
    assert r.status_code == 403
    assert len(feed(client, member, project)) == before


def test_task_timeline_and_multi_field_update(client, project, member, create_task):
    task = create_task(project, member, title="Docs")
    due = (date.today() + timedelta(days=2)).isoformat()
    client.patch(f"/api/tasks/{task['id']}", json={"priority": "high", "due_date": due}, headers=member.headers)
    items = client.get(f"/api/tasks/{task['id']}/activity", headers=member.headers).json()["data"]["items"]
    assert items[0]["action"] == "task.updated"
    assert items[0]["summary"] == 'updated "Docs": priority, due date'
    assert items[0]["details"]["priority"] == ["Medium", "High"]
    # a no-op update records nothing
    client.patch(f"/api/tasks/{task['id']}", json={"priority": "high"}, headers=member.headers)
    assert len(client.get(f"/api/tasks/{task['id']}/activity", headers=member.headers).json()["data"]["items"]) == 2


def test_audit_trail_survives_deletion(client, db, project, owner, member, create_task):
    from app.models import ActivityLog

    task = create_task(project, owner, title="Temp")
    client.delete(f"/api/tasks/{task['id']}", headers=owner.headers)
    client.delete(f"/api/projects/{project}", headers=owner.headers)
    rows = db.query(ActivityLog).filter(ActivityLog.action.in_(["task.deleted", "project.deleted"])).all()
    assert {r.summary for r in rows} == {'deleted task "Temp"', 'deleted project "Website Revamp"'}
    assert all(r.project_id is None for r in rows)   # project gone, history kept


def test_member_removal_logged_with_unassigned_count(client, project, owner, member, create_task):
    create_task(project, owner, assignee_id=member.id)
    client.delete(f"/api/projects/{project}/members/{member.id}", headers=owner.headers)
    top = feed(client, owner, project)[0]
    assert top["action"] == "member.removed" and top["details"] == {"tasks_unassigned": 1}


def test_personal_audit_trail_includes_sign_ins(client, owner):
    client.post("/api/auth/login", json={"email": owner.email, "password": "wrong-pass1"})
    actions = [i["action"] for i in client.get("/api/activity/me", headers=owner.headers).json()["data"]["items"]]
    assert actions[:3] == ["auth.login_failed", "auth.login", "auth.registered"]
