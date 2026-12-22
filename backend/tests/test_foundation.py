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


def test_m1_openapi_contract(client):
    schema = client.get("/api/openapi.json").json()
    assert "M1" in schema["info"]["title"]
    assert schema["components"]["securitySchemes"]["Session"]["name"] == "finlife_session"
    methods = {(path, method.upper()) for path, ops in schema["paths"].items() for method in ops}
    registered = {(r.path, m) for r in client.app.routes if getattr(r, "include_in_schema", False)
                  for m in r.methods if r.path.startswith("/api/v1/")}
    assert methods == registered
    for path, verb in methods:
        operation = schema["paths"][path][verb.lower()]
        public = (path, verb) in {("/api/v1/health", "GET"), ("/api/v1/auth/session", "POST")}
        assert operation["security"] == ([] if public else [{"Session": []}])
        for param in operation.get("parameters", []):
            if param["name"] == "X-CSRF-Token":
                assert param["required"]
        for code, response in operation["responses"].items():
            assert "X-Request-ID" in response["headers"]
            if code.startswith("4"):
                assert response["content"]["application/json"]["schema"]["$ref"].endswith("/ApiError")
    invalid = client.post("/api/v1/auth/session", json={})
    assert invalid.status_code == 422
    assert invalid.json()["request_id"] == invalid.headers["X-Request-ID"]
    assert set(invalid.json()) == set(schema["components"]["schemas"]["ApiError"]["required"])
    for path, verb, payload in [("/api/v1/health", "get", client.get("/api/v1/health").json()),
                                ("/api/v1/auth/session", "post", sign_in(client).json()),
                                ("/api/v1/me", "get", client.get("/api/v1/me").json())]:
        result = schema["paths"][path][verb]["responses"]["200"]["content"]["application/json"]["schema"]
        assert set(result["required"]) == set(payload)


def test_documented_response_shapes(client):
    paths = client.get("/api/openapi.json").json()["paths"]
    sign_in(client)
    for path, methods in paths.items():
        for method, operation in methods.items():
            for code, response in operation["responses"].items():
                if not code.startswith("2") or code == "204":
                    continue
                if "application/octet-stream" in response["content"]:
                    assert response["content"]["application/octet-stream"]["schema"]["format"] == "binary"
                    continue
                shape = response["content"]["application/json"]["schema"]
                assert shape, (method, path)
                if method == "get" and "{" not in path:
                    result = client.get(path)
                    assert result.status_code == int(code), path
                    data = result.json()
                    if shape.get("type") == "object":
                        assert isinstance(data, dict) and set(shape.get("required", [])) <= data.keys(), path
                    elif shape.get("type") == "array":
                        assert isinstance(data, list), path
