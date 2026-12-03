def refresh(client, token):
    return client.post("/api/auth/refresh", json={"refresh_token": token})


def test_login_returns_both_tokens(client, owner):
    r = client.post("/api/auth/login", json={"email": owner.email, "password": "Passw0rd!"})
    data = r.json()["data"]
    assert data["access_token"] and data["refresh_token"] and data["refresh_expires_at"] > data["expires_at"]


def test_refresh_rotates_tokens(client, owner):
    r = refresh(client, owner.refresh_token)
    assert r.status_code == 200
    new = r.json()["data"]
    assert new["refresh_token"] != owner.refresh_token
    # the new access token works
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {new['access_token']}"})
    assert me.status_code == 200
    # the new refresh token works too
    assert refresh(client, new["refresh_token"]).status_code == 200


def test_reusing_a_refresh_token_revokes_the_family(client, owner):
    first = refresh(client, owner.refresh_token).json()["data"]
    # attacker replays the original (already used) token
    r = refresh(client, owner.refresh_token)
    assert r.status_code == 401
    # ...so the legitimate newer token is revoked as well
    assert refresh(client, first["refresh_token"]).status_code == 401


def test_token_types_cannot_be_swapped(client, owner):
    # a refresh token is not accepted as an access token
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {owner.refresh_token}"}).status_code == 401
    # an access token is not accepted as a refresh token
    assert refresh(client, owner.token).status_code == 401


def test_logout_revokes_refresh_token(client, owner):
    r = client.post("/api/auth/logout", json={"refresh_token": owner.refresh_token}, headers=owner.headers)
    assert r.status_code == 200
    assert refresh(client, owner.refresh_token).status_code == 401
    assert client.get("/api/auth/me", headers=owner.headers).status_code == 401


def test_invalid_refresh_token(client):
    assert refresh(client, "not-a-token").status_code == 401
    assert client.post("/api/auth/refresh", json={}).status_code == 422
