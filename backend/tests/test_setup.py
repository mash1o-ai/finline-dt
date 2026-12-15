import runpy
import sqlite3
import sys
from contextlib import closing

from fastapi.testclient import TestClient

from app.main import create_app


def test_clean_setup(tmp_path, monkeypatch):
    path = tmp_path / "new" / "finlife.sqlite"
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("FINLIFE_DB", str(path))
    accounts = {"demo": "synthetic first passphrase", "guest": "synthetic second passphrase"}
    passwords = iter(accounts.values())
    monkeypatch.setattr("getpass.getpass", lambda prompt: next(passwords))

    def cli(*args):
        monkeypatch.setattr(sys, "argv", ["app", *args])
        runpy.run_module("app", run_name="__main__")

    cli("migrate")
    for username in accounts:
        cli("provision", username)

    with closing(sqlite3.connect(path)) as database:
        owners = dict(database.execute("SELECT username, id FROM account"))
    cli("migrate")

    with TestClient(create_app(path)) as client:
        for username, other in [("demo", "guest"), ("guest", "demo")]:
            response = client.post("/api/v1/auth/session", json={
                "username": username, "password": accounts[username],
            })
            assert response.status_code == 200
            identity = response.json()
            assert identity["id"] == owners[username]
            own = client.get(f"/api/v1/synthetic/{owners[username]}")
            assert own.status_code == 200
            assert client.get(f"/api/v1/synthetic/{owners[other]}").status_code == 404

            headers = {"X-CSRF-Token": identity["csrf_token"]}
            assert client.delete("/api/v1/auth/session", headers=headers).status_code == 204
            # Replay the authenticated request with the original session cookie.
            assert client.send(own.request).status_code == 401
