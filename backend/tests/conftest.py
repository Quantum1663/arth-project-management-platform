"""
Test setup.

Tests run against an in-memory SQLite database by default, so they need no
Postgres and finish in seconds. Set TEST_DATABASE_URL to run them against
Postgres instead (CI does this).

Every test gets a fresh, empty database.
"""
import os

os.environ.setdefault("BCRYPT_ROUNDS", "4")  # must be set before the app is imported
os.environ.setdefault("JOBS_ENABLED", "false")  # tests call jobs directly
os.environ.setdefault("SMTP_HOST", "")
os.environ.setdefault("UPLOAD_DIR", __import__("tempfile").mkdtemp(prefix="arth-uploads-"))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.database.base import Base
from app.database.connection import get_db
from app.main import app

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "sqlite://")


@pytest.fixture()
def engine():
    if TEST_DATABASE_URL.startswith("sqlite"):
        engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False}, poolclass=StaticPool)

        @event.listens_for(engine, "connect")
        def _fk_on(dbapi_conn, _):
            dbapi_conn.execute("PRAGMA foreign_keys=ON")  # SQLite needs this for ON DELETE CASCADE
    else:
        engine = create_engine(TEST_DATABASE_URL)

    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture()
def db(engine):
    session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()
    yield session
    session.close()


@pytest.fixture()
def client(engine):
    TestSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def _get_db():
        s = TestSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


class UserHandle:
    """A registered + logged-in test user."""

    def __init__(self, client: TestClient, name: str):
        self.email = f"{name}@example.com"
        r = client.post("/api/auth/register", json={"name": name.title(), "email": self.email, "password": "Passw0rd!"})
        assert r.status_code == 201, r.text
        self.id = r.json()["data"]["id"]
        r = client.post("/api/auth/login", json={"email": self.email, "password": "Passw0rd!"})
        self.token = r.json()["data"]["access_token"]
        self.refresh_token = r.json()["data"]["refresh_token"]
        self.headers = {"Authorization": f"Bearer {self.token}"}


@pytest.fixture()
def make_user(client):
    return lambda name: UserHandle(client, name)


@pytest.fixture()
def owner(make_user):
    return make_user("owner")


@pytest.fixture()
def member(make_user):
    return make_user("member")


@pytest.fixture()
def outsider(make_user):
    return make_user("outsider")


@pytest.fixture()
def project(client, owner, member):
    """A project owned by `owner` with `member` added."""
    r = client.post("/api/projects", json={"name": "Website Revamp", "description": "Q1"}, headers=owner.headers)
    pid = r.json()["data"]["id"]
    client.post(f"/api/projects/{pid}/members", json={"user_id": member.id}, headers=owner.headers)
    return pid


@pytest.fixture()
def create_task(client):
    def _create(project_id, user, **fields):
        body = {"title": "A task", **fields}
        r = client.post(f"/api/projects/{project_id}/tasks", json=body, headers=user.headers)
        assert r.status_code == 201, r.text
        return r.json()["data"]
    return _create
