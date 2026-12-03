"""
Redis cache, used for dashboard statistics.

Why only the dashboard? It runs several aggregate queries (COUNT/SUM over all
of a user's tasks) and is loaded on every visit to the home page, so it's the
most expensive read for the least-changing data.

Design rules:
- The cache is optional. If REDIS_URL is empty or Redis is down, every call
  quietly does nothing and the app reads from Postgres as usual. The cache
  must never be the reason a request fails.
- Invalidation, not just expiry. Whenever something in a project changes,
  every member's cached dashboard is deleted right after the database commit,
  so nobody sees stale numbers. The TTL is only a safety net.
"""
import json
import logging
import time

from sqlalchemy import event, select
from sqlalchemy.orm import Session

from app.core.config import settings

logger = logging.getLogger("app.cache")

try:
    import redis
except ImportError:  # pragma: no cover
    redis = None


class Cache:
    RETRY_AFTER_SECONDS = 30

    def __init__(self, url: str):
        self.url = url
        self.client = None
        self._down_until = 0.0

    def _get_client(self):
        if not self.url or redis is None or time.monotonic() < self._down_until:
            return None
        if self.client is None:
            self.client = redis.Redis.from_url(self.url, socket_timeout=0.5, socket_connect_timeout=0.5)
        return self.client

    def _failed(self, exc: Exception) -> None:
        # Back off for a while instead of paying a timeout on every request
        logger.warning("Redis unavailable (%s); serving without cache for %ss", exc, self.RETRY_AFTER_SECONDS)
        self._down_until = time.monotonic() + self.RETRY_AFTER_SECONDS

    def get_json(self, key: str):
        client = self._get_client()
        if client is None:
            return None
        try:
            raw = client.get(key)
            return json.loads(raw) if raw else None
        except Exception as exc:
            self._failed(exc)
            return None

    def set_json(self, key: str, value, ttl: int) -> None:
        client = self._get_client()
        if client is None:
            return
        try:
            client.set(key, json.dumps(value, default=str), ex=ttl)
        except Exception as exc:
            self._failed(exc)

    def delete(self, *keys: str) -> None:
        client = self._get_client()
        if client is None or not keys:
            return
        try:
            client.delete(*keys)
        except Exception as exc:
            self._failed(exc)


cache = Cache(settings.REDIS_URL)


def dashboard_key(user_id: int) -> str:
    return f"dashboard:v1:{user_id}"


# ---- invalidation tied to the database transaction --------------------------

def mark_project_changed(db: Session, project_id: int, actor_id: int | None = None) -> None:
    """Remember whose dashboards to clear. Actually cleared only after COMMIT."""
    from app.models import ProjectMember  # local import: models import this module's package

    db.flush()  # include pending changes, e.g. a member added in this same transaction
    user_ids = set(db.scalars(select(ProjectMember.user_id).where(ProjectMember.project_id == project_id)))
    if actor_id:
        user_ids.add(actor_id)
    db.info.setdefault("cache_keys_to_clear", set()).update(dashboard_key(u) for u in user_ids)


@event.listens_for(Session, "after_commit")
def _clear_after_commit(session: Session) -> None:
    keys = session.info.pop("cache_keys_to_clear", None)
    if keys:
        cache.delete(*keys)


@event.listens_for(Session, "after_rollback")
def _discard_after_rollback(session: Session) -> None:
    session.info.pop("cache_keys_to_clear", None)   # nothing changed, keep the cache
