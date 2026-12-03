import fakeredis
import pytest

from app.core.cache import cache, dashboard_key


@pytest.fixture()
def redis_cache(monkeypatch):
    fake = fakeredis.FakeRedis()
    monkeypatch.setattr(cache, "url", "redis://fake")
    monkeypatch.setattr(cache, "client", fake)
    monkeypatch.setattr(cache, "_down_until", 0.0)
    return fake


def stats(client, user):
    r = client.get("/api/dashboard/stats", headers=user.headers)
    assert r.status_code == 200
    return r.headers["X-Cache"], r.json()["data"]


def test_second_request_is_served_from_cache(client, project, owner, redis_cache):
    assert stats(client, owner)[0] == "MISS"
    assert stats(client, owner)[0] == "HIT"
    assert redis_cache.ttl(dashboard_key(owner.id)) > 0          # expires as a safety net


def test_changes_invalidate_every_members_dashboard(client, project, owner, member, redis_cache, create_task):
    stats(client, owner)
    stats(client, member)
    create_task(project, member)                                  # a change in the shared project
    hit_owner, data_owner = stats(client, owner)
    hit_member, data_member = stats(client, member)
    assert (hit_owner, hit_member) == ("MISS", "MISS")
    assert data_owner["total_tasks"] == data_member["total_tasks"] == 1


def test_new_member_dashboard_refreshes(client, owner, outsider, redis_cache):
    pid = client.post("/api/projects", json={"name": "Fresh"}, headers=owner.headers).json()["data"]["id"]
    assert stats(client, outsider)[1]["total_projects"] == 0     # now cached
    client.post(f"/api/projects/{pid}/members", json={"user_id": outsider.id}, headers=owner.headers)
    hit, data = stats(client, outsider)
    assert hit == "MISS" and data["total_projects"] == 1


def test_rejected_change_keeps_cache(client, project, member, redis_cache, create_task):
    task = create_task(project, member)
    stats(client, member)
    r = client.patch(f"/api/tasks/{task['id']}", json={"status": "completed"}, headers=member.headers)
    assert r.status_code == 403                                    # rolled back
    assert stats(client, member)[0] == "HIT"


def test_app_works_when_redis_is_down(client, project, owner, monkeypatch):
    class Broken:
        def get(self, *a):
            raise ConnectionError("redis down")
        set = delete = get
    monkeypatch.setattr(cache, "url", "redis://down")
    monkeypatch.setattr(cache, "client", Broken())
    monkeypatch.setattr(cache, "_down_until", 0.0)
    hit, data = stats(client, owner)
    assert hit == "MISS" and data["total_projects"] == 1


def test_against_real_redis_if_running(client, project, owner, monkeypatch):
    redis = pytest.importorskip("redis")
    real = redis.Redis.from_url("redis://localhost:6379/15")
    try:
        real.ping()
    except Exception:
        pytest.skip("no local Redis server")
    real.flushdb()
    monkeypatch.setattr(cache, "url", "redis://localhost:6379/15")
    monkeypatch.setattr(cache, "client", real)
    monkeypatch.setattr(cache, "_down_until", 0.0)
    assert [stats(client, owner)[0] for _ in range(2)] == ["MISS", "HIT"]
    real.flushdb()
