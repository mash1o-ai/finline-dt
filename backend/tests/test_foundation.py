import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.storage import migrate, provision


@pytest.fixture
def client(tmp_path):
    path = tmp_path / "test.sqlite"
    migrate(path)
    provision(path, "alice", "synthetic passphrase one")
    provision(path, "bob", "synthetic passphrase two")
    with TestClient(create_app(path, throttle_limit=2)) as client:
        yield client


def sign_in(client, user="alice"):
    return client.post("/api/v1/auth/session", json={
        "username": user, "password": "synthetic passphrase one" if user == "alice"
        else "synthetic passphrase two",
    })


def test_health_and_protected_session(client):
    assert client.get("/api/v1/health").json() == {"status": "ok"}
    assert client.get("/api/v1/me").status_code == 401
    response = sign_in(client)
    assert response.status_code == 200
    assert "httponly" in response.headers["set-cookie"].lower()
    assert client.get("/api/v1/me").json()["username"] == "alice"


def test_scope_and_logout(client):
    identity = sign_in(client).json()
    cookie = client.cookies.get("finlife_session")
    target = identity["id"]
    assert client.get(f"/api/v1/synthetic/{target}").status_code == 200
    assert client.delete("/api/v1/auth/session").status_code == 403
    assert client.delete("/api/v1/auth/session", headers={"X-CSRF-Token": identity["csrf_token"]}).status_code == 204
    client.cookies.set("finlife_session", cookie)
    assert client.get("/api/v1/me").status_code == 401
    client.cookies.clear()
    assert sign_in(client, "bob").status_code == 200
    assert client.get(f"/api/v1/synthetic/{target}").status_code == 404


def test_login_throttle_and_safe_errors(client, caplog):
    for _ in range(2):
        assert client.post("/api/v1/auth/session", json={"username": "alice", "password": "secret-input"}).status_code == 401
    denied = sign_in(client)
    assert denied.status_code == 429
    assert denied.json()["request_id"] == denied.headers["X-Request-ID"]
    assert "secret-input" not in denied.text + caplog.text


def test_diagnostics_are_scoped(client):
    alice = sign_in(client).json()
    denied = client.get("/api/v1/synthetic/other").headers["X-Request-ID"]
    assert any(event["request_id"] == denied for event in client.get("/api/v1/me/activity").json())
    bob = sign_in(client, "bob").json()
    assert alice["id"] != bob["id"]
    assert all(event["request_id"] != denied for event in client.get("/api/v1/me/activity").json())


def test_session_expires(tmp_path):
    path = tmp_path / "expiry.sqlite"
    migrate(path)
    provision(path, "alice", "synthetic passphrase one")
    now = [100]
    with TestClient(create_app(path, clock=lambda: now[0])) as client:
        assert sign_in(client).status_code == 200
        now[0] += 8 * 3600
        assert client.get("/api/v1/me").status_code == 401


def test_preview_login_accepts_only_configured_origin(tmp_path):
    path = tmp_path / "preview.sqlite"
    migrate(path)
    provision(path, "alice", "synthetic passphrase one")
    origin = "https://preview.example.test"
    with TestClient(create_app(path, preview_origin=origin), base_url="http://proxy") as client:
        credentials = {"username": "alice", "password": "synthetic passphrase one"}
        for rejected in ("https://unrelated.example.test", "http://proxy"):
            assert client.post("/api/v1/auth/session", json=credentials,
                               headers={"Origin": rejected}).status_code == 403
        response = client.post("/api/v1/auth/session", json=credentials, headers={"Origin": origin})
        assert response.status_code == 200
        assert "; secure" in response.headers["set-cookie"].lower()
        cookie = response.headers["set-cookie"].lower()
        assert cookie.startswith("__host-finlife_preview=")
        assert "samesite=none" in cookie and "partitioned" in cookie
        signed_in = response.headers["set-cookie"].split(";", 1)[0]
        headers = {"Cookie": signed_in, "X-CSRF-Token": response.json()["csrf_token"]}
        assert client.get("/api/v1/me", headers=headers).status_code == 200
        logout = client.delete("/api/v1/auth/session", headers=headers)
        assert logout.status_code == 204
        assert "partitioned" in logout.headers["set-cookie"].lower()
        assert client.get("/api/v1/me", headers=headers).status_code == 401


def test_swagger_docs_and_schema_are_served_locally(client):
    response = client.get("/api/docs")
    assert response.status_code == 200
    assert "/api/openapi.json" in response.text
    for asset in ("swagger-ui-bundle.js", "swagger-ui.css", "favicon-32x32.png"):
        url = "/api/docs-assets/" + asset
        assert url in response.text
        assert client.get(url).status_code == 200
    schema = client.get("/api/openapi.json").json()
    assert "/api/v1/health" in schema["paths"]
    assert "/api/v1/auth/session" in schema["paths"]
    parameters = schema["paths"]["/api/v1/auth/session"]["delete"]["parameters"]
    assert any(item["name"] == "X-CSRF-Token" and item["in"] == "header" for item in parameters)
