from pathlib import Path

from app.core.config import settings


def upload(client, task_id, user, name="notes.txt", content=b"hello world", ctype="text/plain"):
    return client.post(f"/api/tasks/{task_id}/attachments", files={"file": (name, content, ctype)},
                       headers=user.headers)


def stored_files():
    return {p.name for p in Path(settings.UPLOAD_DIR).iterdir()}


def test_upload_list_and_download(client, project, owner, member, create_task):
    task = create_task(project, owner)
    r = upload(client, task["id"], member)
    assert r.status_code == 201
    att = r.json()["data"]
    assert att["filename"] == "notes.txt" and att["size_bytes"] == 11 and att["uploader"]["id"] == member.id

    items = client.get(f"/api/tasks/{task['id']}/attachments", headers=owner.headers).json()["data"]
    assert [i["id"] for i in items] == [att["id"]]

    d = client.get(f"/api/attachments/{att['id']}/download", headers=owner.headers)
    assert d.status_code == 200 and d.content == b"hello world"
    assert d.headers["content-disposition"].startswith("attachment")


def test_outsider_has_no_access(client, project, owner, outsider, create_task):
    task = create_task(project, owner)
    att = upload(client, task["id"], owner).json()["data"]
    assert upload(client, task["id"], outsider).status_code == 403
    assert client.get(f"/api/tasks/{task['id']}/attachments", headers=outsider.headers).status_code == 403
    assert client.get(f"/api/attachments/{att['id']}/download", headers=outsider.headers).status_code == 403


def test_delete_policy_uploader_or_owner(client, project, owner, member, make_user, create_task):
    third = make_user("third")
    client.post(f"/api/projects/{project}/members", json={"user_id": third.id}, headers=owner.headers)
    task = create_task(project, owner)
    a1 = upload(client, task["id"], member).json()["data"]
    a2 = upload(client, task["id"], member).json()["data"]
    assert a1["can_delete"] is True

    r = client.delete(f"/api/attachments/{a1['id']}", headers=third.headers)          # not uploader, not owner
    assert r.status_code == 403 and r.json()["error"]["details"]["action"] == "attachment:delete"
    assert client.delete(f"/api/attachments/{a1['id']}", headers=member.headers).status_code == 200   # uploader
    assert client.delete(f"/api/attachments/{a2['id']}", headers=owner.headers).status_code == 200    # owner


def test_rejected_files(client, project, owner, create_task, monkeypatch):
    task = create_task(project, owner)
    r = upload(client, task["id"], owner, name="evil.exe", content=b"MZ")
    assert r.status_code == 415
    assert upload(client, task["id"], owner, content=b"").status_code == 422
    before = stored_files()
    monkeypatch.setattr(settings, "MAX_UPLOAD_MB", 0)
    r = upload(client, task["id"], owner, content=b"x" * 10)
    assert r.status_code == 413
    assert stored_files() == before          # the half-written file was cleaned up


def test_path_traversal_filename_is_neutralised(client, project, owner, create_task):
    task = create_task(project, owner)
    att = upload(client, task["id"], owner, name="../../etc/passwd.txt").json()["data"]
    assert att["filename"] == "passwd.txt"


def test_deleting_task_removes_files(client, project, owner, create_task):
    task = create_task(project, owner)
    before = stored_files()
    upload(client, task["id"], owner)
    added = stored_files() - before
    assert len(added) == 1
    assert client.delete(f"/api/tasks/{task['id']}", headers=owner.headers).status_code == 200
    assert not (added & stored_files())


def test_upload_is_logged(client, project, owner, create_task):
    task = create_task(project, owner, title="Spec")
    upload(client, task["id"], owner, name="spec.pdf", content=b"%PDF-1.4", ctype="application/pdf")
    top = client.get(f"/api/tasks/{task['id']}/activity", headers=owner.headers).json()["data"]["items"][0]
    assert top["action"] == "attachment.added" and top["summary"] == 'attached "spec.pdf" to "Spec"'
