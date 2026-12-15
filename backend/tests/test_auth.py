from tests.conftest import register


def test_register_login_and_me(client):
    u = register(client, "Alice@Example.com")
    assert client.get("/api/me", headers=u["headers"]).json()["email"] == "alice@example.com"
    r = client.post("/api/auth/login", json={"email": "alice@example.com", "password": "Passw0rd1"})
    assert r.status_code == 200 and r.json()["access_token"]
    assert "httponly" in r.headers["set-cookie"].lower()


def test_auth_failures(client):
    register(client, "bob@example.com")
    assert client.post("/api/auth/login", json={"email": "bob@example.com", "password": "wrongpass1"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "Passw0rd1"}).status_code == 401
    dup = client.post("/api/auth/register", json={"email": "bob@example.com", "password": "Passw0rd1", "full_name": "B"})
    assert dup.status_code == 409
    weak = client.post("/api/auth/register", json={"email": "c@example.com", "password": "short", "full_name": "C"})
    assert weak.status_code == 422 and "8 characters" in weak.json()["error"]["message"]
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/me", headers={"Authorization": "Bearer nonsense"}).status_code == 401


def test_refresh_rotation_and_reuse_detection(client, user):
    client.cookies.clear()
    r1 = client.post("/api/auth/refresh", cookies={"foodde_refresh": user["cookie"]})
    assert r1.status_code == 200
    new_cookie = r1.cookies.get("foodde_refresh")
    assert new_cookie and new_cookie != user["cookie"]
    client.cookies.clear()
    # replaying the old token is treated as theft: whole family revoked
    assert client.post("/api/auth/refresh", cookies={"foodde_refresh": user["cookie"]}).status_code == 401
    client.cookies.clear()
    assert client.post("/api/auth/refresh", cookies={"foodde_refresh": new_cookie}).status_code == 401


def test_logout_revokes_refresh(client, user):
    client.post("/api/auth/logout", cookies={"foodde_refresh": user["cookie"]})
    client.cookies.clear()
    assert client.post("/api/auth/refresh", cookies={"foodde_refresh": user["cookie"]}).status_code == 401


def test_profile_health_and_password_change(client, user):
    r = client.patch("/api/me", headers=user["headers"], json={"age": 21, "gender": "male", "location": "Chennai"})
    assert r.json()["location"] == "Chennai"
    assert client.patch("/api/me", headers=user["headers"], json={"age": 500}).status_code == 422
    h = client.put("/api/me/health", headers=user["headers"], json={"allergies": ["peanut", "milk"], "diet": "vegan", "conditions": ["diabetes"], "avoid_ingredients": [" Palm Oil "]})
    assert h.json() == {"allergies": ["milk", "peanut"], "diet": "vegan", "conditions": ["diabetes"], "avoid_ingredients": ["palm oil"]}
    assert client.put("/api/me/health", headers=user["headers"], json={"allergies": ["kryptonite"]}).status_code == 422
    assert client.post("/api/auth/change-password", headers=user["headers"], json={"current_password": "bad", "new_password": "NewPassw0rd"}).status_code == 400
    assert client.post("/api/auth/change-password", headers=user["headers"], json={"current_password": "Passw0rd1", "new_password": "NewPassw0rd"}).status_code == 204
    assert client.post("/api/auth/login", json={"email": user["email"], "password": "NewPassw0rd"}).status_code == 200


def test_delete_account(client, user):
    assert client.request("DELETE", "/api/me", headers=user["headers"], json={"password": "nope"}).status_code == 400
    assert client.request("DELETE", "/api/me", headers=user["headers"], json={"password": "Passw0rd1"}).status_code == 204
    assert client.get("/api/me", headers=user["headers"]).status_code == 401
