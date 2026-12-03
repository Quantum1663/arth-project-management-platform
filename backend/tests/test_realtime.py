import pytest
from starlette.websockets import WebSocketDisconnect


def connect(client, project_id, user):
    return client.websocket_connect(f"/api/ws/projects/{project_id}?token={user.token}")


def test_members_receive_live_task_events(client, project, owner, member, create_task):
    with connect(client, project, owner) as ws:
        task = create_task(project, member, title="Live task")
        msg = ws.receive_json()
        assert msg["type"] == "task.created" and msg["task_id"] == task["id"]
        assert msg["actor"]["name"] == "Member" and msg["summary"] == 'created "Live task"'

        client.patch(f"/api/tasks/{task['id']}", json={"status": "in_progress"}, headers=member.headers)
        msg = ws.receive_json()
        assert msg["type"] == "task.updated" and msg["summary"] == 'moved "Live task" to In Progress'


def test_ping_pong(client, project, owner):
    with connect(client, project, owner) as ws:
        ws.send_text("ping")
        assert ws.receive_json() == {"type": "pong"}


def test_outsider_and_bad_token_are_rejected(client, project, outsider):
    with pytest.raises(WebSocketDisconnect) as exc:
        with connect(client, project, outsider) as ws:
            ws.receive_json()
    assert exc.value.code == 4403
    with pytest.raises(WebSocketDisconnect) as exc:
        with client.websocket_connect(f"/api/ws/projects/{project}?token=garbage") as ws:
            ws.receive_json()
    assert exc.value.code == 4401


def test_removed_member_is_disconnected(client, project, owner, member):
    with connect(client, project, member) as ws:
        client.delete(f"/api/projects/{project}/members/{member.id}", headers=owner.headers)
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_json()
        assert exc.value.code == 4403
