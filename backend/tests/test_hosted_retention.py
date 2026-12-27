"""Run only on an isolated cluster with CREATEDB permission."""
import os
import time
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from sqlalchemy.engine import make_url

from app import hosted_retention as retention
from app.storage import engine_for, migrate, provision


@pytest.mark.skipif(not os.getenv("FINLIFE_TEST_CLUSTER"), reason="Requires disposable PostgreSQL cluster")
def test_replay(monkeypatch):
    base = make_url(os.environ["FINLIFE_TEST_CLUSTER"])
    names = ["erase_"+uuid4().hex for _ in range(3)]
    live, ledger, restored = names
    def url(name):
        return base.set(database=name, drivername="postgresql+psycopg")
    def dsn(name):
        return url(name).set(drivername="postgresql").render_as_string(hide_password=False)
    with psycopg.connect(dsn(base.database), autocommit=True) as admin:
        engines = []
        try:
            for name in (live, ledger):
                admin.execute("CREATE DATABASE "+name)
            monkeypatch.setenv("FINLIFE_DELETION_DSN", dsn(ledger))
            migrate(url(live))
            for name in ("owner","successor"):
                provision(url(live),name,"synthetic passphrase")
            source = engine_for(url(live))
            engines.append(source)
            retention.enrol(source)
            with source.begin() as db:
                owner, successor = db.exec_driver_sql("SELECT id FROM account ORDER BY username").scalars()
                db.exec_driver_sql("INSERT INTO family VALUES ('group','Family')")
                db.exec_driver_sql("INSERT INTO family_membership VALUES ('group',?,'admin',1,NULL,NULL)",(owner,))
                db.exec_driver_sql("INSERT INTO finance_version VALUES ('v',?,1,2100000000,1,1,0)",(owner,))
                db.exec_driver_sql("INSERT INTO hosted_model VALUES (?,'demo','demo',?)",(owner,b'test'))
            origin = "https://test.local"
            def client():
                return TestClient(create_app(url(live), preview_origin=origin), base_url=origin,
                                  headers={"Origin":origin})
            password = {"password":"synthetic passphrase"}
            def login(api):
                auth = api.post("/api/v1/auth/session",json=dict(password,username="owner"))
                api.headers["X-CSRF-Token"] = auth.json()["csrf_token"]
            route = "/api/v1/me/deletion-request"
            with client() as api:
                login(api)
                item = api.post("/api/v1/instruments",json=dict(label="Private",category="account",kind="Cash"))
                upload = api.post("/api/v1/documents",data={"instrument_id":item.json()["id"],"kind":"Statement"},
                                  files={"file":("test.txt",b"Balance: 35000","text/plain")})
                assert upload.status_code == 201
                shared = api.post("/api/v1/families/group/planning/records",json={
                    "kind":"bill","label":"Utilities","amount_paise":50000,
                    "due_on":"2027-02-01","payer_id":owner})
                assert shared.status_code == 201, shared.text
                assert api.put(route,json=password).json()["status"] == "ready_to_confirm"
                assert api.post(route+"/execute",json=password).status_code == 409
            source.dispose()
            admin.execute("CREATE DATABASE "+restored+" TEMPLATE "+live)
            with source.begin() as db:
                db.exec_driver_sql("UPDATE family_membership SET role='member'")
                db.exec_driver_sql("INSERT INTO family_membership VALUES ('group',?,'admin',2,NULL,NULL)",(successor,))
            with client() as api:
                login(api)
                assert api.post(route+"/execute",json=password).status_code == 204
                assert api.get("/api/v1/me").status_code == 401
            retention.startup(source)
            target = engine_for(url(restored))
            engines.append(target)
            with pytest.raises(RuntimeError):
                retention.startup(target)
            with pytest.raises(ValueError):
                retention.reconcile(target, snapshot_at=0)
            for _ in range(2):
                retention.reconcile(target,snapshot_at=int(time.time())-60)
            retention.startup(target)
            for engine in engines:
                with engine.connect() as db:
                    assert not db.exec_driver_sql("SELECT id FROM account WHERE id=?",(owner,)).first()
                    for table in ("hosted_model","session","instrument_document","finance_version","instrument"):
                        assert not db.exec_driver_sql(f"SELECT * FROM {table}").first()
                    assert db.exec_driver_sql("SELECT label FROM family_plan_record").scalar()=="Utilities"
                    history = db.exec_driver_sql("SELECT actor_id,details,purge_after FROM family_plan_history").all()
                    assert history and all(r.actor_id.startswith("former-") and owner not in r.details
                                           and r.purge_after for r in history)
                    assert db.exec_driver_sql("SELECT account_id FROM family_membership WHERE role='admin'").scalar()==successor
            with retention.journal() as log:
                log.execute("DELETE FROM erasure")
            with pytest.raises(RuntimeError):
                retention.startup(target)
            monkeypatch.delenv("FINLIFE_DELETION_DSN")
            with pytest.raises(KeyError):
                retention.startup(target)
        finally:
            for engine in engines:
                engine.dispose()
            for name in reversed(names):
                admin.execute("DROP DATABASE IF EXISTS "+name)
