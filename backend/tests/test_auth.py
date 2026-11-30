def test_register_success_hides_password(client):
    r = client.post("/api/auth/register", json={"name": "Sami", "email": "SAMI@x.com", "password": "secret123"})
    assert r.status_code == 201
    data = r.json()["data"]
    assert data["email"] == "sami@x.com"  # normalised to lowercase
    assert "password" not in data and "password_hash" not in data


def test_register_duplicate_email(client, owner):
    r = client.post("/api/auth/register", json={"name": "Again", "email": owner.email, "password": "secret123"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "CONFLICT"


def test_register_validation_errors(client):
    r = client.post("/api/auth/register", json={"name": "S", "email": "not-an-email", "password": "short"})
    assert r.status_code == 422
    fields = {d["field"] for d in r.json()["error"]["details"]}
    assert fields == {"name", "email", "password"}


def test_register_weak_password(client):
    r = client.post("/api/auth/register", json={"name": "Sami", "email": "a@x.com", "password": "onlyletters"})
    assert r.status_code == 422


def test_login_wrong_password(client, owner):
    r = client.post("/api/auth/login", json={"email": owner.email, "password": "wrong-pass1"})
    assert r.status_code == 401
    assert r.json()["error"]["message"] == "Invalid email or password"


def test_protected_route_requires_token(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_me_and_logout_revokes_token(client, owner):
    assert client.get("/api/auth/me", headers=owner.headers).json()["data"]["id"] == owner.id
    assert client.post("/api/auth/logout", headers=owner.headers).status_code == 200
    r = client.get("/api/auth/me", headers=owner.headers)
    assert r.status_code == 401
    assert r.json()["error"]["message"] == "Token has been revoked"
