"""The hosted demo keeps SQLite state and requires the Vercel gateway."""

from fastapi.testclient import TestClient

from app.main import create_app
from app.storage import migrate, provision


ORIGIN = "https://demo.example"
SECRET = "synthetic-gateway-secret-used-in-tests"
PASSWORD = "synthetic local demonstration secret"


def test_gateway_auth_and_persistent_records(tmp_path):
    database = tmp_path / "demo.sqlite"
    migrate(database)
    provision(database, "demo", PASSWORD)

    def client():
        return TestClient(
            create_app(database, preview_origin=ORIGIN, gateway_secret=SECRET, local_retention=True),
            base_url=ORIGIN,
        )

    def sign_in(browser):
        return browser.post("/api/v1/auth/session", headers={"Origin": ORIGIN, "X-Finlife-Gateway": SECRET},
                            json={"username": "demo", "password": PASSWORD})

    with client() as first:
        assert first.get("/api/v1/health").status_code == 200
        assert first.get("/api/v1/me").status_code == 403
        assert first.post("/api/v1/auth/session", headers={"X-Finlife-Gateway": SECRET},
                          json={"username": "demo", "password": PASSWORD}).status_code == 403
        login = sign_in(first)
        assert login.status_code == 200, login.text
        cookie = login.headers["set-cookie"]
        assert "__Host-finlife=" in cookie and "Secure" in cookie and "SameSite=strict" in cookie
        headers = {"Origin": ORIGIN, "X-Finlife-Gateway": SECRET, "X-CSRF-Token": login.json()["csrf_token"]}
        item = first.post("/api/v1/instruments", headers=headers, json={
            "label": "Synthetic cash account", "category": "account", "kind": "Cash",
        })
        assert item.status_code == 201, item.text
        assert first.post("/api/v1/me/deletion-request/execute", headers=headers,
                          json={"password": PASSWORD}).status_code == 404

    with client() as restarted:
        login = sign_in(restarted)
        assert login.status_code == 200
        read = restarted.get("/api/v1/instruments", headers={"X-Finlife-Gateway": SECRET})
        assert read.status_code == 200
        assert [item["label"] for item in read.json()] == ["Synthetic cash account"]
        headers["X-CSRF-Token"] = login.json()["csrf_token"]
        assert restarted.delete("/api/v1/auth/session", headers=headers).status_code == 204
        assert restarted.get("/api/v1/me", headers=headers).status_code == 401
