from datetime import date, timedelta


def test_dashboard_stats(client, project, owner, member, create_task):
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    create_task(project, owner, assignee_id=member.id)
    create_task(project, owner, status="in_progress")
    create_task(project, owner, status="completed", description="d", due_date=tomorrow, assignee_id=owner.id)
    client.post("/api/projects", json={"name": "Empty project"}, headers=owner.headers)

    s = client.get("/api/dashboard/stats", headers=owner.headers).json()["data"]
    assert s["total_projects"] == 2
    assert s["active_projects"] == 1  # only the project with unfinished tasks
    assert (s["total_tasks"], s["completed_tasks"], s["pending_tasks"]) == (3, 1, 2)
    assert s["completion_rate"] == 33.3

    s = client.get("/api/dashboard/stats", headers=member.headers).json()["data"]
    assert s["total_projects"] == 1 and s["assigned_to_me"] == 1
    assert s["my_open_tasks"][0]["project_name"] == "Website Revamp"
