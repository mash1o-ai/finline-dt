"""Supplement the tracked M1 scenarios with API-only contract checks."""
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.storage import migrate, provision


class M1ContractTest(TestCase):
    def test_reference_and_reversible_actions(self):
        path = Path(self.enterContext(TemporaryDirectory())) / "api.sqlite"
        migrate(path)
        password = "synthetic contract passphrase"
        provision(path, "reviewer", password)
        client = self.enterContext(TestClient(create_app(path)))

        def call(method, path, data=None, status=200):
            response = client.request(method, "/api/v1/" + path, json=data)
            self.assertEqual(response.status_code, status, path)
            if status != 204:
                return response.json()

        self.assertEqual(call("GET", "health"), {"status": "ok"})
        session = call("POST", "auth/session", {"username": "reviewer", "password": password})
        client.headers["X-CSRF-Token"] = session["csrf_token"]
        self.assertIsInstance(call("GET", "me/activity"), list)
        self.assertEqual(call("GET", "calculation-rules"), [])
        call("PUT", "me/deletion-request", {"password": password})
        call("DELETE", "me/deletion-request", status=204)
        self.assertEqual(call("GET", "me/deletion-request")["status"], "not_requested")

        item = call("POST", "instruments", {"label": "Test savings", "category": "account",
                                            "kind": "Savings account"}, 201)
        self.assertIsNone(call("GET", "instruments/" + item["id"])["rate_type"])
        family = call("POST", "families", {"name": "Test household"}, 201)
        records = f"families/{family['id']}/planning/records"
        record = call("POST", records, {"kind": "account", "label": "Joint account"}, 201)
        link = f"{records}/{record['id']}/link"
        call("PUT", link, {"instrument_id": item["id"]}, 204)
        call("DELETE", link + "/" + item["id"], status=204)

        today = datetime.now(UTC).date()
        client.headers["Idempotency-Key"] = "review-plan"
        plan = dict(label="Test loan", kind="Home loan", rate_type="floating", principal=300000,
                    percent="0", months=3, effective_on=today.isoformat(),
                    first_due=(today + timedelta(days=3)).isoformat(), source="Synthetic")
        preview = call("POST", "loan-plans", plan)
        self.assertEqual(len(preview["schedule"]), 3)
        saved = call("POST", "loan-plans", dict(plan, approved=preview["schedule"]))
        self.assertIn("instrument_id", saved)
        rate_type = client.get("/api/openapi.json").json()["components"]["schemas"]["InstrumentView"]["properties"]["rate_type"]
        self.assertIn(None, rate_type["enum"])
