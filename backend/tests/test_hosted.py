"""Validate the hosted application against a disposable PostgreSQL schema."""

import os
from urllib.parse import urlparse
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.storage import engine_for, migrate, provision

URL = os.environ.get("FINLIFE_TEST_POSTGRES_URL")
ORIGIN = "https://finlife-preview.example"
PASSWORD = "synthetic hosted smoke password"


@pytest.mark.skipif(not URL, reason="hosted tests require a disposable loopback PostgreSQL server")
def test_hosted_auth_and_forecast_survive_a_new_app_instance():
    from sqlalchemy.engine import make_url

    assert urlparse(URL).hostname in {"127.0.0.1", "localhost"}
    schema = "hosted_test_" + uuid4().hex
    base = engine_for(URL)
    with base.begin() as connection:
        connection.exec_driver_sql(f"CREATE SCHEMA {schema}")
    scoped = make_url(URL).update_query_dict({"options": f"-csearch_path={schema}"}).render_as_string(hide_password=False)
    try:
        migrate(scoped, "0008")
        migrate(scoped)
        provision(scoped, "owner", PASSWORD)
        with TestClient(create_app(scoped, hosted=True), base_url=ORIGIN, headers={"Origin": ORIGIN}) as first:
            assert first.get("/api/v1/health").status_code == 200
            payload = {"username": "owner", "password": PASSWORD}
            assert first.post("/api/v1/auth/session", json=payload, headers={"Origin": "https://unrelated.example"}).status_code == 403
            login = first.post("/api/v1/auth/session", json=payload)
            assert login.status_code == 200
            assert "__Host-finlife=" in login.headers["set-cookie"]
            assert all(flag in login.headers["set-cookie"].lower() for flag in ("secure", "httponly", "samesite=strict"))
            first.headers["X-CSRF-Token"] = login.json()["csrf_token"]
            account = first.post("/api/v1/instruments", json={"label": "Cash", "category": "account", "kind": "Cash"})
            assert account.status_code == 201
            day = first.get("/api/v1/forecast").json()["as_of"]
            value = first.post(f"/api/v1/instruments/{account.json()['id']}/valuations",
                               json={"observed_on": day, "amount_paise": 120_000})
            assert value.status_code == 201
            cookies, headers = dict(first.cookies), dict(first.headers)

        with TestClient(create_app(scoped, hosted=True), base_url=ORIGIN, cookies=cookies, headers=headers) as second:
            assert second.get("/api/v1/me").status_code == 200
            assert second.get("/api/v1/forecast").json()["starting_cash_paise"] == 120_000
            assert second.post("/api/v1/me/deletion-request/execute", json={"password": PASSWORD}).status_code == 404
            assert second.delete("/api/v1/auth/session").status_code == 204
            assert second.get("/api/v1/me").status_code == 401
    finally:
        with base.begin() as connection:
            connection.exec_driver_sql(f"DROP SCHEMA {schema} CASCADE")
        base.dispose()
