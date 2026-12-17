"""Verify opt-in local execution and retention against disposable SQLite databases."""

import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app.local_retention import DAY, maintain, managed_backup, managed_restore, retention_directory
from backend.app.main import create_app
from backend.app.storage import migrate, provision


class LocalRetentionAcceptanceTest(TestCase):
    password = "synthetic local retention passphrase"

    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.path = Path(folder) / "retention.sqlite"
        migrate(self.path)
        self.now = 1_800_000_000
        for name in ("owner", "member"):
            provision(self.path, name, self.password)

    def api(self, client, method, route, data=None, status=200):
        response = client.request(method, "/api/v1" + route, json=data)
        self.assertEqual(response.status_code, status, response.text)
        return response.json() if response.content else None

    def sign_in(self, client, username):
        auth = self.api(client, "POST", "/auth/session", {"username": username, "password": self.password})
        client.headers["X-CSRF-Token"] = auth["csrf_token"]
        return auth["id"]

    def local_app(self):
        return create_app(self.path, clock=lambda: self.now, local_retention=True)

    def test_local_delete_backup_restore_and_expiry(self):
        app = self.local_app()
        with TestClient(app) as owner, TestClient(app) as member, TestClient(app) as other_session:
            owner_id = self.sign_in(owner, "owner")
            member_id = self.sign_in(member, "member")
            self.sign_in(other_session, "owner")
            group = self.api(owner, "POST", "/families", {"name": "Retention family"}, 201)["id"]
            root = "/families/" + group
            invite = self.api(owner, "POST", root + "/invitations", {"username": "member"}, 201)["id"]
            self.api(member, "POST", f"/invitations/{invite}/accept")
            personal = self.api(owner, "POST", "/instruments", {
                "label": "Unshared private record", "category": "account", "kind": "Bank",
            }, 201)["id"]
            grant = root + "/grants/" + personal
            self.api(owner, "PUT", grant, self.api(owner, "GET", grant))
            joint = self.api(owner, "POST", root + "/planning/records", {
                "kind": "account", "label": "Joint account", "amount_paise": 123_000, "observed_on": "2027-01-15",
            }, 201)["id"]
            self.api(owner, "PUT", root + f"/planning/records/{joint}/link", {"instrument_id": personal}, 204)
            bill = self.api(owner, "POST", root + "/planning/records", {
                "kind": "bill", "label": "Shared bill", "amount_paise": 50_000,
                "due_on": "2027-02-01", "payer_id": owner_id,
            }, 201)["id"]
            contributions = root + f"/planning/records/{bill}/contributions"
            key = str(uuid4())
            self.api(owner, "PUT", contributions + "/" + key, {
                "amount_paise": 30_000, "pledged_on": "2027-01-20",
            }, 204)
            self.api(owner, "POST", f"{contributions}/{owner_id}/{key}/receive", status=204)
            self.api(owner, "POST", root + f"/planning/records/{bill}/payments", {
                "revision": 1, "amount_paise": 20_000,
            }, 204)
            request = self.api(owner, "PUT", "/me/deletion-request", {"password": self.password})
            self.assertEqual(request["status"], "ready_to_confirm")
            self.api(owner, "POST", "/me/deletion-request/execute", {"password": self.password}, 409)
            self.api(other_session, "GET", "/me")
            snapshot = managed_backup(self.path, int(self.now))
            with self.assertRaises(BlockingIOError):
                managed_restore(self.path, snapshot, int(self.now))

            self.api(owner, "POST", root + "/admin-transfer", {"account_id": member_id})
            self.api(owner, "POST", "/me/deletion-request/execute", {"password": self.password}, 204)
            self.api(other_session, "GET", "/me", status=401)
            self.api(owner, "POST", "/auth/session", {"username": "owner", "password": self.password}, 401)
            result = self.api(member, "GET", root + "/planning")
            records = {item["id"]: item for item in result["records"]}
            self.assertEqual(records[joint]["linked_count"], 0)
            self.assertEqual(records[bill]["paid_paise"], 20_000)
            self.assertEqual(records[bill]["received_paise"], 30_000)
            self.assertIsNone(records[bill]["payer_id"])
            self.assertTrue(records[bill]["contributions"][0]["account_id"].startswith("former-"))
            audit = self.api(member, "GET", root + f"/planning/records/{bill}/history")
            self.assertNotIn(owner_id, json.dumps(audit))
            self.assertNotIn('"actor": "owner"', json.dumps(audit))
            with sqlite3.connect(self.path) as connection:
                self.assertEqual(connection.execute("SELECT count(*) FROM instrument").fetchone(), (0,))
                self.assertEqual(connection.execute("PRAGMA foreign_key_check").fetchall(), [])

        self.now += DAY
        managed_restore(self.path, snapshot, int(self.now))
        with TestClient(self.local_app()) as client:
            self.api(client, "POST", "/auth/session", {"username": "owner", "password": self.password}, 401)
            self.sign_in(client, "member")
            self.assertEqual(self.api(client, "GET", root)["role"], "admin")
            self.assertEqual(self.api(client, "GET", root + "/shared-items"), [])
            result = self.api(client, "GET", root + "/planning")
            bill_row = next(item for item in result["records"] if item["id"] == bill)
            self.assertEqual((bill_row["received_paise"], bill_row["paid_paise"]), (30_000, 20_000))

        self.now += 29 * DAY
        maintain(self.path, int(self.now))
        self.assertFalse(snapshot.exists())
        with self.assertRaises(ValueError):
            managed_restore(self.path, snapshot, int(self.now))

        self.now += 60 * DAY
        maintain(self.path, int(self.now))
        with sqlite3.connect(self.path) as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM family_plan_history WHERE purge_after IS NOT NULL").fetchone(), (0,))
            self.assertEqual(connection.execute("SELECT amount_paise FROM family_payment_day WHERE record_id = ?", (bill,)).fetchone(), (20_000,))
            self.assertEqual(connection.execute("SELECT amount_paise FROM family_balance_day WHERE record_id = ?", (joint,)).fetchone(), (123_000,))
            self.assertEqual(connection.execute("SELECT count(*) FROM former_member").fetchone(), (1,))
        self.assertEqual(list(retention_directory(self.path).glob("backup-*.sqlite")), [])

    def test_hosted_mode_cannot_execute(self):
        with TestClient(create_app(self.path, clock=lambda: self.now)) as client:
            self.sign_in(client, "owner")
            self.api(client, "PUT", "/me/deletion-request", {"password": self.password})
            self.api(client, "POST", "/me/deletion-request/execute", {"password": self.password}, 404)
            self.api(client, "GET", "/me")
