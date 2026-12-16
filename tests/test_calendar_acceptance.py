"""M1 calendar and allocation acceptance at the authenticated API boundary."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.storage import migrate, provision

PASSWORD = "synthetic calendar acceptance passphrase"


class CalendarAcceptanceTest(TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        database = Path(stack.enter_context(TemporaryDirectory())) / "calendar.sqlite"
        migrate(database)
        for username in ("owner", "outsider"):
            provision(database, username, PASSWORD)
        self.now = self.timestamp(20)
        self.app = create_app(database, clock=lambda: self.now)
        self.client = stack.enter_context(TestClient(self.app))
        self.login()
        self.instrument_id = self.call("POST", "/instruments", {
            "label": "Calendar fixture", "kind": "Custom", "category": "custom",
        }, 201)["id"]

    @staticmethod
    def timestamp(day):
        return datetime(2027, 1, day, tzinfo=UTC).timestamp()

    def login(self):
        response = self.client.post("/api/v1/auth/session", json={"username": "owner", "password": PASSWORD})
        self.assertEqual(response.status_code, 200)
        self.token = response.json()["csrf_token"]

    def call(self, method, url, body=None, expected=200, key=None):
        headers = {"X-CSRF-Token": self.token}
        if key:
            headers["Idempotency-Key"] = key
        response = self.client.request(method, "/api/v1" + url, json=body, headers=headers)
        self.assertEqual(response.status_code, expected, response.text)
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        return response.json() if expected != 204 else None

    def event(self, label, kind, gross, due_on, certainty="confirmed"):
        return self.call("POST", f"/instruments/{self.instrument_id}/events", {
            "label": label, "kind": kind, "gross_paise": gross, "due_on": due_on, "certainty": certainty,
        }, 201)

    def move(self, event, date, certainty=None):
        return self.call("PATCH", "/inventory/events/" + event["id"], {
            **{key: event[key] for key in ("label", "kind", "gross_paise", "credit_paise", "revision")},
            "due_on": date, "certainty": certainty or event["certainty"],
        })

    def assign_body(self, bill, income, amount, priority):
        return {"revision": bill["revision"], "priority": priority,
                "assignments": [{"income_id": income["id"], "requested_paise": amount}]}

    def assign(self, bill, income, amount, priority=100):
        return self.call("PUT", f"/occurrences/{bill['id']}/allocations",
                         self.assign_body(bill, income, amount, priority))

    def coverage(self, bill):
        return next(row for row in self.call("GET", "/income-allocations") if row["bill_id"] == bill["id"])

    def pay(self, event, amount, day, key):
        return self.call("POST", f"/occurrences/{event['id']}/settlements", {
            "revision": event["revision"], "amount_paise": amount, "settled_on": day,
        }, 201, key)

    def test_month_end_reminder_and_commitment_closure(self):
        commitment = self.call("POST", "/commitments", {
            "instrument_id": self.instrument_id, "label": "Monthly fee", "kind": "bill",
            "frequency": "monthly", "starts_on": "2027-01-31", "gross_paise": 500_000,
        }, 201)["id"]
        generated = self.call("GET", "/occurrences")
        self.assertEqual([e["due_on"] for e in generated], ["2027-01-31", "2027-02-28", "2027-03-31"])
        self.assertEqual(self.call("POST", "/commitments/materialize")["created"], 0)
        self.assertEqual(self.call("GET", "/reminders"), [])
        self.now = self.timestamp(25)
        self.login()
        first = generated[0]
        self.assertEqual([r["id"] for r in self.call("GET", "/reminders")], [first["id"]])
        self.call("POST", f"/reminders/{first['id']}/dismiss", expected=204)
        self.assertEqual(self.call("GET", "/reminders"), [])
        self.assertEqual(self.call("GET", "/occurrences")[0]["remaining_paise"], 500_000)
        self.pay(first, 500_000, "2027-01-25", "january")
        self.call("POST", f"/commitments/{commitment}/close", expected=204)
        self.assertEqual(self.call("POST", "/commitments/materialize")["created"], 0)
        history = self.call("GET", "/occurrences")
        self.assertEqual([r["status"] for r in history], ["settled", "cancelled", "cancelled"])
        self.assertEqual(history[0]["settlements"][0]["amount_paise"], 500_000)
        self.assertEqual(self.call("GET", "/reminders"), [])

    def test_partial_payment_remains_overdue_once(self):
        bill = self.event("Water bill", "bill", 500_000, "2027-01-21")
        sent = self.pay(bill, 300_000, "2027-01-20", "partial")
        self.assertEqual(self.pay(bill, 300_000, "2027-01-20", "partial"), sent)
        self.now = self.timestamp(22)
        self.login()
        events = self.call("GET", "/occurrences")
        self.assertEqual(len(events), 1)
        self.assertEqual((events[0]["settled_paise"], events[0]["remaining_paise"]), (300_000, 200_000))
        self.assertTrue(events[0]["overdue"])
        self.assertEqual(len(events[0]["settlements"]), 1)
        self.assertEqual(self.call("GET", "/reminders")[0]["remaining_paise"], 200_000)
        self.call("POST", f"/reminders/{bill['id']}/dismiss", expected=204)
        moved = self.move(events[0], "2027-01-24")
        self.assertEqual(moved["remaining_paise"], 200_000)
        self.assertFalse(moved["overdue"])
        self.assertEqual(len(self.call("GET", "/reminders")), 1)
        self.call("POST", f"/occurrences/{bill['id']}/cancel", expected=204)
        cancelled = self.call("GET", "/occurrences")[0]
        self.assertEqual(cancelled["status"], "cancelled")
        self.assertEqual(cancelled["settled_paise"], 300_000)

    def test_reschedule_income_recalculates_gap(self):
        bill = self.event("Chit instalment", "chit_instalment", 800_000, "2027-01-24")
        income = self.event("Confirmed FD interest", "passive_income", 500_000, "2027-01-23")
        self.assertEqual(self.assign(bill, income, 500_000)["gap_paise"], 300_000)
        self.assertEqual(self.call("GET", "/inventory/summary")["cash_received_paise"], 0)
        self.move(income, "2027-01-25")
        allocation = self.coverage(bill)
        self.assertEqual(allocation["gap_paise"], 800_000)
        self.assertEqual(allocation["assignments"][0]["reason"], "income_late")

    def test_competing_allocations_follow_priority_without_overspending(self):
        first = self.event("Early bill", "bill", 400_000, "2027-01-24")
        second = self.event("Priority bill", "bill", 400_000, "2027-01-25")
        income = self.event("Income", "earned_income", 500_000, "2027-01-23")
        with TestClient(self.app, cookies=dict(self.client.cookies)) as another:
            with ThreadPoolExecutor(max_workers=2) as executor:
                futures = [executor.submit(
                    client.put, f"/api/v1/occurrences/{bill['id']}/allocations",
                    json=self.assign_body(bill, income, 400_000, priority),
                    headers={"X-CSRF-Token": self.token},
                ) for client, bill, priority in [(self.client, first, 100), (another, second, 10)]]
                self.assertEqual([result.result(timeout=15).status_code for result in futures], [200, 200])
        self.assertEqual(self.coverage(second)["covered_paise"], 400_000)
        self.assertEqual(self.coverage(first)["covered_paise"], 100_000)
        self.assertEqual(self.coverage(first)["gap_paise"], 300_000)
        # Clearing the higher-priority bill makes the released income usable again.
        second_now = next(row for row in self.call("GET", "/occurrences") if row["id"] == second["id"])
        self.call("PUT", f"/occurrences/{second['id']}/allocations", {
            "revision": second_now["revision"], "assignments": [],
        })
        self.assertEqual(self.coverage(first)["covered_paise"], 400_000)

    def test_late_unknown_estimated_and_private_income(self):
        bill = self.event("Insurance", "bill", 1_000_000, "2027-01-25")
        bonus = self.event("Bonus", "earned_income", 1_500_000, "2027-01-26", "estimated")
        first = self.assign(bill, bonus, 1_000_000)
        self.assertEqual(first["covered_paise"], 0)
        self.assertEqual(first["assignments"][0]["reason"], "income_late")
        bonus = self.move(bonus, None)
        self.assertEqual(self.coverage(bill)["assignments"][0]["reason"], "income_date_unknown")
        self.move(bonus, "2027-01-24")
        self.assertEqual(self.coverage(bill)["assignments"][0]["reason"], "income_estimated")
        with TestClient(self.app) as outsider:
            signed_in = outsider.post("/api/v1/auth/session", json={"username": "outsider", "password": PASSWORD}).json()
            headers = {"X-CSRF-Token": signed_in["csrf_token"]}
            for route in ("/occurrences", "/commitments", "/reminders", "/income-allocations"):
                self.assertEqual(outsider.get("/api/v1" + route).json(), [])
            self.assertEqual(outsider.post(
                f"/api/v1/reminders/{bill['id']}/dismiss", headers=headers,
            ).status_code, 404)
            own_item = outsider.post("/api/v1/instruments", headers=headers, json={
                "label": "Own bill", "kind": "Custom", "category": "bill",
            }).json()
            own_bill = outsider.post(f"/api/v1/instruments/{own_item['id']}/events", headers=headers, json={
                "label": "Own obligation", "kind": "bill", "gross_paise": 100_000, "due_on": "2027-01-25",
            }).json()
            self.assertEqual(outsider.put(
                f"/api/v1/occurrences/{own_bill['id']}/allocations",
                json=self.assign_body(own_bill, bonus, 100_000, 100), headers=headers,
            ).status_code, 404)
