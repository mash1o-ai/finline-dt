"""BR-08 acceptance cases, registered in the feature validation gate."""

from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.storage import migrate, provision


class ForecastAcceptanceTest(TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        path = Path(directory) / "forecast.sqlite"
        migrate(path)
        self.now = datetime(2027, 1, 15, tzinfo=UTC)
        password = "synthetic forecast passphrase"
        provision(path, "fixture", password)
        self.path = path
        self.password = password
        self.app = create_app(path, clock=lambda: self.now.timestamp())
        self.client = self.enterContext(TestClient(self.app))
        self.sign_in(self.client, "fixture", password)

    def sign_in(self, client, username, password):
        response = client.post("/api/v1/auth/session", json={"username": username, "password": password})
        self.assertEqual(response.status_code, 200, response.text)
        client.headers["X-CSRF-Token"] = response.json()["csrf_token"]

    def api(self, method, route, payload=None, status=200):
        response = self.client.request(method, "/api/v1" + route, json=payload)
        self.assertEqual(response.status_code, status, response.text)
        return response.json() if response.content else None

    def item(self, category):
        return self.api("POST", "/instruments", {
            "category": category, "label": category, "kind": category,
        }, 201)["id"]

    def opening(self, amount, day="2027-01-15"):
        self.api("POST", f"/instruments/{self.item('account')}/valuations",
                 {"observed_on": day, "amount_paise": amount}, 201)

    def event(self, instrument, kind, due, amount, **fields):
        return self.api("POST", f"/instruments/{instrument}/events",
                        {"kind": kind, "label": kind, "due_on": due, "gross_paise": amount, **fields}, 201)

    def pay(self, event, amount, day):
        self.client.headers["Idempotency-Key"] = event["id"]
        self.api("POST", f"/occurrences/{event['id']}/settlements",
                 {"revision": event["revision"], "settled_on": day, "amount_paise": amount}, 201)
        self.client.headers.pop("Idempotency-Key")

    def rule(self, version, start, end, percent, status=201):
        return self.api("POST", "/calculation-rules", {
            "product": "Illustrative", "jurisdiction": "IN", "version": version,
            "starts_on": start, "ends_before": end, "annual_percent": percent,
            "source_url": "https://example.invalid/illustrative", "reviewed_on": "2027-01-15",
        }, status)

    def accrual(self, **values):
        return self.api("POST", "/calculation-rules/accrual", {
            "product": "Illustrative", "jurisdiction": "IN", "principal_paise": 10_000_000,
            "starts_on": "2026-12-31", "ends_before": "2027-01-02", **values,
        })

    def test_partial_forecast(self):
        self.event(self.item("income"), "earned_income", None, 900_000)
        self.event(self.item("bill"), "bill", "2027-01-20", 1_000_000)
        without_opening = self.api("GET", "/forecast")
        self.assertIsNone(without_opening["first_gap"])
        self.assertIsNone(without_opening["series"][0]["available_cash_paise"])
        self.opening(800_000)
        result = self.api("GET", "/forecast")
        self.assertEqual(result["first_gap"], {"date": "2027-01-20", "amount_paise": 200_000})
        self.assertIn("missing_date", [entry["code"] for entry in result["missing_inputs"]])
        self.assertEqual(self.api("GET", "/forecast"), result)
        with TestClient(self.app) as anonymous:
            self.assertEqual(anonymous.get("/api/v1/forecast").status_code, 401)

    def test_opening_and_maturity(self):
        bill = self.event(self.item("bill"), "bill", "2027-01-10", 300_000)
        self.pay(bill, 300_000, "2027-01-10")
        self.opening(800_000, "2027-01-12")
        self.event(self.item("investment"), "fd_maturity", "2027-01-20", 10_500_000,
                   expected_interest_paise=500_000)
        later = self.event(self.item("income"), "earned_income", "2027-01-13", 100_000)
        self.pay(later, 100_000, "2027-01-13")
        result = self.api("GET", "/forecast")
        self.assertEqual(result["recorded_change_paise"], 100_000)
        maturity = result["series"][0]
        self.assertEqual(maturity["available_cash_paise"], 11_400_000)
        self.assertEqual(maturity["events"][0]["income_paise"], 500_000)
        self.assertEqual(maturity["events"][0]["returned_principal_paise"], 10_000_000)

    def test_horizons_agree(self):
        self.opening(800_000)
        bill = self.item("bill")
        self.event(bill, "bill", "2027-02-04", 100_000)
        self.event(bill, "bill", "2027-03-16", 200_000)
        near = self.api("GET", "/forecast?horizon_days=30")
        full = self.api("GET", "/forecast?horizon_days=90")
        self.assertEqual(near["series"], full["series"][:1])
        self.assertEqual(len(full["series"]), 2)
        self.api("GET", "/forecast?horizon_days=31", status=422)

    def test_partial_reimbursement(self):
        item = self.item("income")
        receipt = self.event(item, "refund", "2027-01-11", 600_000)
        self.pay(receipt, 400_000, "2027-01-11")
        self.opening(400_000)
        self.api("PATCH", f"/inventory/events/{receipt['id']}", {
            "revision": receipt["revision"] + 1, "label": "Refund", "kind": "refund",
            "due_on": "2027-01-18", "gross_paise": 600_000,
        })
        row, = self.api("GET", "/forecast")["series"]
        movement, = row["events"]
        self.assertEqual((row["date"], row["cash_change_paise"], movement["certainty"]),
                         ("2027-01-18", 200_000, "estimated"))

    def test_rule_boundary_and_fixed_at_opening(self):
        self.rule("v1", "2026-01-01", "2027-01-01", "5")
        self.rule("v2", "2027-01-01", None, "7")
        report = self.accrual()
        self.assertEqual(report["interest_paise"], 3288)
        self.assertEqual([part["rule"]["version"] for part in report["segments"]], ["v1", "v2"])
        self.assertEqual(self.accrual(opening_on="2026-05-01")["interest_paise"], 2740)

    def test_rule_overlap_and_missing_gap(self):
        self.rule("v1", "2026-01-01", "2027-01-01", "5")
        self.rule("overlap", "2026-12-31", "2027-01-05", "7", status=409)
        self.rule("v2", "2027-01-02", None, "7")
        report = self.accrual()
        self.assertIsNone(report["interest_paise"])
        self.assertEqual(report["missing_rule_on"], "2027-01-01")

    def test_loan_rate_respects_contractual_reset(self):
        self.rule("prior", "2026-01-01", "2027-01-01", "8")
        self.rule("new", "2027-01-01", None, "9")
        for mode, day, expected in (("floating", "2027-01-31", "9"), ("floating", "2027-02-01", "10"),
                                    ("fixed", "2027-02-01", "9"), ("hybrid", "2027-02-01", "9")):
            report = self.api("POST", "/loan-rates/preview", {
                "product": "Illustrative", "jurisdiction": "IN", "mode": mode, "contracted_percent": "9",
                "spread_percent": "1", "reset_on": "2027-02-01", "as_of": day,
                "fixed_until": "2027-04-01" if mode == "hybrid" else None,
                **({"reset_on": "2027-04-01"} if mode == "hybrid" else {}),
            })
            self.assertEqual(report["annual_percent"], expected)

    def test_verified_schedule_revision_and_incomplete_terms(self):
        self.opening(2_300_000)
        loan = self.item("liability")
        january = self.event(loan, "debt_payment", "2027-01-05", 2_200_000)
        self.pay(january, 2_200_000, "2027-01-05")
        february = self.event(loan, "debt_payment", "2027-02-05", 2_200_000)
        route = f"/instruments/{loan}/loan-revisions"
        body = {"source": "Synthetic lender notice", "verified": True, "effective_on": "2027-02-05",
                "instalments": [{"event_id": february["id"], "revision": february["revision"],
                                 "due_on": "2027-02-05", "amount_paise": 2_350_000}]}
        self.assertEqual(self.api("POST", route, body, 201)["status"], "pending")
        pending = self.api("GET", "/forecast")
        self.assertEqual(pending["series"][0]["cash_change_paise"], -2_200_000)
        self.assertIn("unconfirmed_loan_revision", [row["code"] for row in pending["missing_inputs"]])
        body.update(reset_on="2027-02-01", treatment="emi", rate={
            "product": "Home loan", "jurisdiction": "IN", "mode": "fixed", "contracted_percent": "0",
            "as_of": "2027-02-05", "reset_on": "2027-02-01", "outstanding_paise": 2_200_000,
            "remaining_months": 1, "repayment_treatment": "emi",
        })
        self.assertEqual(self.api("POST", route, body, 201)["status"], "confirmed")
        self.api("POST", route, body, 409)
        self.assertEqual(self.api("GET", route)[0]["previous_schedule"][0]["gross_paise"], 2_200_000)
        final = self.api("GET", "/forecast")
        self.assertEqual(len(final["series"]), 1)
        self.assertEqual(final["series"][0]["cash_change_paise"], -2_350_000)
        self.assertEqual(final["first_gap"]["amount_paise"], 50_000)
        difference, = final["loan_revisions"][0]["modeled_differences"]
        self.assertEqual((difference["modeled_emi_paise"], difference["lender_emi_paise"]), (2_200_000, 2_350_000))
        self.now = datetime(2027, 2, 2, tzinfo=UTC)
        self.sign_in(self.client, "fixture", self.password)
        self.assertEqual(self.api("GET", "/reminders")[0]["remaining_paise"], 2_350_000)
        past = next(row for row in self.api("GET", "/occurrences") if row["id"] == january["id"])
        self.assertEqual(past["settled_paise"], 2_200_000)

    def test_catalog_and_forecast_are_private_to_account(self):
        self.opening(800_000)
        self.event(self.item("bill"), "bill", "2027-02-05", 2_200_000)
        self.rule("v1", "2026-01-01", None, "5")
        provision(self.path, "second", self.password)
        with TestClient(self.app) as second:
            self.sign_in(second, "second", self.password)
            self.assertEqual(second.get("/api/v1/calculation-rules").json(), [])
            result = second.get("/api/v1/forecast").json()
            self.assertIsNone(result["starting_cash_paise"])
            self.assertEqual(result["series"], [])

    def test_extension_retry_and_schedule_shortening(self):
        loan = self.item("liability")
        route = f"/instruments/{loan}/loan-revisions"
        initial = self.event(loan, "debt_payment", "2027-02-05", 2_200_000)
        body = {"source": "Lender notice", "verified": True, "effective_on": "2027-02-01",
                "reset_on": "2027-02-01", "treatment": "tenure", "instalments": [
                    {"action": "cancel", "event_id": initial["id"], "revision": initial["revision"]},
                    {"action": "add", "due_on": "2027-03-05", "amount_paise": 2_200_000}]}
        self.client.headers["Idempotency-Key"] = "revision-1"
        applied = self.api("POST", route, body, 201)
        self.assertEqual(self.api("POST", route, body, 201), applied)
        self.api("POST", route, {**body, "source": "Different notice"}, 409)
        row, = self.api("GET", "/forecast")["series"]
        self.assertEqual(row["date"], "2027-03-05")

    def test_repayment_preview_and_open_rule_transition(self):
        self.rule("v1", "2026-01-01", None, "5")
        self.api("POST", "/calculation-rules?close_previous=true", {
            "product": "Illustrative", "jurisdiction": "IN", "version": "v2", "starts_on": "2027-01-01",
            "annual_percent": "7", "source_url": "https://example.invalid/illustrative",
            "reviewed_on": "2027-01-15",
        }, 201)
        self.assertEqual(self.accrual()["interest_paise"], 3288)
        preview = self.api("POST", "/loan-rates/preview", {
            "product": "Illustrative", "jurisdiction": "IN", "mode": "fixed", "contracted_percent": "0",
            "as_of": "2027-02-01", "outstanding_paise": 100_000, "remaining_months": 3,
            "repayment_treatment": "emi",
        })["repayment"]
        self.assertEqual((preview["emi_paise"], preview["final_emi_paise"], preview["months"]), (33333, 33334, 3))

    def test_monthly_plan_reprices_only_future_emis(self):
        self.opening(1000000)
        body = dict(label="Laptop", kind="EMI purchase", rate_type="floating", principal=300000,
                    percent="0", months=3, effective_on="2027-01-15", first_due="2027-01-31", source="Statement")
        self.client.headers["Idempotency-Key"] = "create"
        preview = self.api("POST", "/loan-plans", body)
        self.assertEqual([row["due_on"] for row in preview["schedule"]],
                         ["2027-01-31", "2027-02-28", "2027-03-31"])
        self.assertEqual(self.api("GET", "/occurrences"), [])
        approved = dict(body, approved=preview["schedule"])
        result = self.api("POST", "/loan-plans", approved)
        self.assertEqual(self.api("POST", "/loan-plans", approved), result)
        self.client.headers["Idempotency-Key"] = "reset"
        update = dict(body, **result, percent="12", effective_on="2027-02-01",
                      first_due="2027-02-28", principal=200000, months=2)
        new = self.api("POST", "/loan-plans", update)
        self.api("POST", "/loan-plans", dict(update, approved=preview["schedule"]), 409)
        self.api("POST", "/loan-plans", dict(update, approved=new["schedule"]))
        events = self.api("GET", "/occurrences")
        self.assertEqual(len(events), 3)
        self.assertEqual(events[0]["gross_paise"], 100000)
        self.assertGreater(events[1]["gross_paise"], 100000)
        dashboard = self.api("GET", "/dashboard?horizon_days=90")
        self.assertEqual(dashboard["current"]["liabilities_paise"], 300000)
        self.assertEqual(events[2]["due_on"], "2027-03-31")
        self.assertEqual(next(i for i in dashboard["items"] if i["category"] == "liability")["annual_percent"], "0")
        self.now = datetime(2027, 2, 1, tzinfo=UTC)
        self.sign_in(self.client, "fixture", self.password)
        later = self.api("GET", "/dashboard")
        self.assertEqual(later["current"]["liabilities_paise"], 200000)
        self.assertEqual(next(i for i in later["items"] if i["category"] == "liability")["annual_percent"], "12")
        self.assertEqual(dashboard["forecast"]["series"][-1]["available_cash_paise"],
                         1000000 - sum(row["gross_paise"] for row in events))

    def test_income_interruption(self):
        self.opening(100_000)
        income = self.item("income")
        salary = self.api("POST", "/commitments", dict(
            instrument_id=income, label="Salary", kind="earned_income", gross_paise=300_000,
            starts_on="2027-01-20", frequency="monthly"), 201)["id"]
        self.event(income, "earned_income", "2027-01-20", 50_000)
        self.event(self.item("bill"), "bill", "2027-01-21", 200_000)
        before = self.api("GET", "/forecast")
        inputs = self.api("GET", "/scenarios/inputs")
        self.assertEqual(inputs["through"], "2027-07-14")
        body = dict(kind="income_interruption", source_id=salary, revision=inputs["revision"],
                    starts_on="2027-01-15", ends_on=inputs["through"])
        path = "/scenarios/compare"
        result = self.api("POST", path, body)
        self.assertEqual(result, self.api("POST", path, body))
        self.assertEqual(result["first_gap"], {"date":"2027-01-21", "amount_paise":50000})
        self.assertIsNone(result["baseline_gap"])
        self.assertEqual(result["series"][-1]["difference_paise"], -1800000)
        self.assertEqual(self.api("POST", path, dict(body, starts_on="2027-02-01",
                         ends_on="2027-02-28"))["series"][-1]["difference_paise"], -300000)
        self.assertEqual(before, self.api("GET", "/forecast"))
        self.api("POST", path, dict(body, source_id="other"), 422)
        denied = self.client.post("/api/v1"+path, json=body, headers={"X-CSRF-Token":"wrong"})
        self.assertEqual(denied.status_code, 403)
        provision(self.path, "other", self.password)
        with TestClient(self.app) as other:
            self.sign_in(other, "other", self.password)
            own = other.get("/api/v1/scenarios/inputs").json()
            self.assertEqual(own["sources"], [])
            self.assertEqual(other.post("/api/v1"+path, json=body).status_code, 409)
            self.assertEqual(other.post("/api/v1"+path, json=dict(body, revision=own["revision"])).status_code, 422)
        self.event(income, "passive_income", "2027-02-01", 900)
        self.api("POST", path, body, 409)

    def test_recurring_expense(self):
        path = "/scenarios/compare"
        body = dict(kind="recurring_expense", amount_paise=600000,
                    starts_on="2027-01-31", ends_on="2027-03-31")
        body["revision"] = self.api("GET", "/scenarios/inputs")["revision"]
        unknown = self.api("POST", path, body)
        self.assertIsNone(unknown["minimum_paise"])
        self.assertTrue(unknown["missing_inputs"])
        self.opening(1200000)
        self.event(self.item("bill"), "bill", "2027-01-25", 700000)
        body["revision"] = self.api("GET", "/scenarios/inputs")["revision"]
        result = self.api("POST", path, body)
        self.assertEqual(result["first_gap"], {"date":"2027-01-31", "amount_paise":100000})
        self.assertEqual(result["minimum_paise"], -1300000)
        self.assertEqual([(r["date"], r["difference_paise"]) for r in result["series"] if r["impact_paise"]],
                         [("2027-01-31",-600000), ("2027-02-28",-1200000), ("2027-03-31",-1800000)])
        self.assertEqual(len(self.api("GET", "/occurrences")), 1)
        self.api("POST", path, dict(body, amount_paise=0), 422)
        self.api("POST", path, dict(body, ends_on="2028-01-01"), 422)
        with TestClient(self.app) as anonymous:
            self.assertEqual(anonymous.post("/api/v1"+path, json=body).status_code, 401)
