"""Individual dashboard cases for the M1 feature gate."""

from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.storage import migrate, provision


class DashboardAcceptanceTest(TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        path = Path(directory) / "dashboard.sqlite"
        migrate(path)
        self.password = "synthetic dashboard test passphrase"
        for name in ("dashboard", "other"):
            provision(path, name, self.password)
        self.app = create_app(path, clock=lambda: datetime(2027, 12, 4, tzinfo=UTC).timestamp())
        self.client = self.sign_in("dashboard")

    def sign_in(self, username):
        client = self.enterContext(TestClient(self.app))
        response = client.post("/api/v1/auth/session", json={"username": username, "password": self.password})
        self.assertEqual(response.status_code, 200)
        client.headers["X-CSRF-Token"] = response.json()["csrf_token"]
        return client

    def post(self, path, body, headers=None):
        response = self.client.post("/api/v1" + path, json=body, headers=headers)
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def item(self, category, kind, **terms):
        return self.post("/instruments", {"label": kind, "category": category, "kind": kind, **terms})["id"]

    def value(self, item, amount, day="2027-12-04"):
        self.post(f"/instruments/{item}/valuations", {"observed_on": day, "amount_paise": amount})

    def event(self, item, kind, amount, due="2027-12-05", **terms):
        return self.post(f"/instruments/{item}/events", {
            "label": kind, "kind": kind, "due_on": due, "gross_paise": amount, **terms,
        })

    def settle(self, occurrence, amount):
        self.post(f"/occurrences/{occurrence['id']}/settlements", {
            "revision": occurrence["revision"], "settled_on": "2027-12-04", "amount_paise": amount,
        }, {"Idempotency-Key": occurrence["id"]})

    def report(self, days=30):
        response = self.client.get(f"/api/v1/dashboard?horizon_days={days}")
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_net_worth_and_monthly_cash_flow(self):
        self.value(self.item("asset", "Property"), 385_000_000)
        self.value(self.item("liability", "Home loan"), 136_500_000)
        income = self.item("income", "Income")
        for item, kind, amount in [(income, "earned_income", 8_000_000), (income, "passive_income", 1_500_000),
                                   (self.item("bill", "Household"), "bill", 6_240_000)]:
            self.settle(self.event(item, kind, amount), amount)
        result = self.report()
        self.assertEqual(result["current"]["net_worth_paise"], 248_500_000)
        month = result["monthly_cash_flow"][-1]
        self.assertEqual((month["income_paise"], month["passive_paise"], month["surplus_paise"]),
                         (9_500_000, 1_500_000, 3_260_000))

    def test_gap_excludes_illiquid_assets_and_private_records(self):
        self.value(self.item("account", "Cash"), 500_000)
        self.value(self.item("asset", "Property"), 100_000_000)
        expected = self.event(self.item("bill", "Rent"), "bill", 1_000_000)
        result = self.report()
        self.assertEqual(result["forecast"]["first_gap"], {"date": "2027-12-05", "amount_paise": 500_000})
        self.assertEqual(result["forecast"]["series"][0]["events"][0]["id"], expected["id"])
        self.assertEqual(len(result["forecast"]["opening_observations"]), 1)
        second = self.sign_in("other").get("/api/v1/dashboard").json()
        self.assertEqual(second["items"], [])
        self.assertIsNone(second["forecast"]["starting_cash_paise"])

    def test_history_keeps_missing_month(self):
        account = self.item("account", "Cash")
        self.value(account, 20_000_000, "2027-10-01")
        self.value(account, 24_000_000)
        history = self.report()["history"][-3:]
        self.assertEqual([row["net_worth_paise"] for row in history], [20_000_000, None, 24_000_000])
        self.assertEqual(history[-1]["observed_on"], "2027-12-04")

    def test_projected_gap_matches_forecast(self):
        self.value(self.item("account", "Cash"), 2_000_000)
        self.event(self.item("bill", "Bill"), "bill", 3_000_000)
        self.event(self.item("income", "Salary"), "earned_income", 1_500_000, "2027-12-06")
        near, full = self.report(30), self.report(90)
        self.assertEqual(near["forecast"]["first_gap"], {"date": "2027-12-05", "amount_paise": 1_000_000})
        self.assertEqual(near["forecast"]["series"], full["forecast"]["series"])
        expected = self.client.get("/api/v1/forecast?horizon_days=30").json()
        self.assertEqual(near["forecast"], expected)

    def test_investments_show_contribution_and_unknown_holding(self):
        holding = self.item("investment", "Mutual fund", cost_basis_paise=4_000_000)
        self.value(holding, 5_000_000)
        contribution = self.event(holding, "investment_contribution", 500_000)
        bond = self.item("investment", "Custom bond")
        items = {item["id"]: item for item in self.report()["items"]}
        self.assertEqual(len(items), 2)
        self.assertEqual(items[bond]["value_status"], "missing")
        self.assertEqual(items[holding]["unrealized_gain_paise"], 1_000_000)
        self.assertEqual([entry["id"] for entry in items[holding]["upcoming"]], [contribution["id"]])

    def test_liabilities_separate_minimum_credit_and_schedule(self):
        card = self.item("liability", "Credit card", credit_limit_paise=10_000_000, minimum_due_paise=250_000)
        self.value(card, 5_000_000)
        loan = self.item("liability", "Home loan", rate_type="floating", next_reset_on="2028-01-01")
        self.event(loan, "debt_payment", 2_000_000)
        items = {item["id"]: item for item in self.report()["items"]}
        self.assertEqual((items[card]["amount_paise"], items[card]["minimum_due_paise"],
                          items[card]["available_credit_paise"]), (5_000_000, 250_000, 5_000_000))
        self.assertEqual((items[loan]["rate_type"], items[loan]["next_reset_on"]), ("floating", "2028-01-01"))
        self.assertEqual(items[loan]["upcoming"][0]["certainty"], "estimated")
