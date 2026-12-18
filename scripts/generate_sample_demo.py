"""Generate the public walkthrough from a disposable synthetic FinLife ledger."""

import json
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID

from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.storage import migrate, provision

ROOT = Path(__file__).resolve().parents[1]
DAY = "2027-01-15"
PASSWORD = "offline fixture generator only"


def sample(client):
    def api(method, path, payload=None, status=200, headers=None):
        response = client.request(method, "/api/v1" + path, json=payload, headers=headers)
        if response.status_code != status:
            raise RuntimeError(f"{method} {path} returned {response.status_code}: {response.text}")
        return response.json() if response.content else None

    me = api("POST", "/auth/session", {"username": "sample", "password": PASSWORD})
    client.headers["X-CSRF-Token"] = me["csrf_token"]

    def item(label, category, kind, amount=None, **details):
        record = api("POST", "/instruments", {
            "label": label, "category": category, "kind": kind, **details,
        }, 201)
        if amount is not None:
            for day, value in [("2026-11-30", amount * 97 // 100), ("2026-12-31", amount * 99 // 100), (DAY, amount)]:
                api("POST", f"/instruments/{record['id']}/valuations",
                    {"observed_on": day, "amount_paise": value * 100}, 201)
        return record["id"]

    def event(instrument, label, kind, amount, date, *, estimated=False, recorded=False):
        entry = api("POST", f"/instruments/{instrument}/events", {
            "label": label, "kind": kind, "gross_paise": amount * 100, "due_on": date,
            "certainty": "estimated" if estimated else "confirmed",
        }, 201)
        if recorded:
            api("POST", f"/occurrences/{entry['id']}/settlements",
                {"revision": entry["revision"], "settled_on": date, "amount_paise": amount * 100}, 201,
                {"Idempotency-Key": label})

    cash = item("Savings account", "account", "Savings account", 18_000)
    fund = item("Index mutual fund", "investment", "Mutual fund", 385_000, cost_basis_paise=32_500_000)
    deposit = item("Fixed deposit", "investment", "Fixed deposit", 500_000, matures_on="2027-03-15")
    loan = item("Home loan", "liability", "Home loan", 865_000, rate_type="floating", next_reset_on="2027-03-01")
    card = item("Credit card", "liability", "Credit card", 35_000, minimum_due_paise=250_000,
                credit_limit_paise=10_000_000)
    item("Apartment", "asset", "Property", 1_600_000)
    income = item("Salary", "income", "Salary")
    bills = item("Household bills", "bill", "Household expense")
    event(income, "January salary", "earned_income", 80_000, "2027-01-05", recorded=True)
    event(cash, "Recorded interest", "passive_income", 1_500, "2027-01-12", recorded=True)
    event(bills, "Groceries paid", "bill", 12_000, "2027-01-13", recorded=True)
    event(loan, "Home loan EMI", "debt_payment", 22_000, "2027-01-20")
    event(card, "Planned card payment", "debt_payment", 6_000, "2027-01-22")
    event(income, "Expected freelance receipt", "earned_income", 15_000, "2027-01-18", estimated=True)
    event(income, "February salary", "earned_income", 80_000, "2027-02-05")
    event(fund, "Monthly SIP", "investment_contribution", 12_000, "2027-02-10")
    api("POST", f"/instruments/{deposit}/events", {
        "label": "FD maturity", "kind": "fd_maturity", "gross_paise": 51_800_000, "due_on": "2027-03-15",
        "expected_interest_paise": 1_800_000, "certainty": "confirmed",
    }, 201)

    family = api("POST", "/families", {"name": "Sample household"}, 201)
    family_path = "/families/" + family["id"]
    planning = family_path + "/planning"
    api("POST", planning + "/records", {
        "kind": "account", "label": "Joint savings", "amount_paise": 5_000_000, "observed_on": DAY,
    }, 201)
    shared = api("POST", planning + "/records", {
        "kind": "bill", "label": "Shared household bill", "amount_paise": 4_500_000,
        "due_on": "2027-01-21", "payer_id": me["id"],
    }, 201)
    api("POST", planning + "/records", {
        "kind": "goal", "label": "Emergency reserve", "amount_paise": 15_000_000, "due_on": "2027-03-01",
    }, 201)
    contributions = planning + "/records/" + shared["id"] + "/contributions"
    received, pledged = str(UUID(int=1)), str(UUID(int=2))
    api("PUT", contributions + "/" + received, {"amount_paise": 2_000_000, "pledged_on": DAY}, 204)
    api("POST", f"{contributions}/{me['id']}/{received}/receive", status=204)
    api("PUT", contributions + "/" + pledged, {"amount_paise": 1_500_000, "pledged_on": "2027-01-18"}, 204)
    return {
        "/families": api("GET", "/families"),
        **{f"{path}?horizon_days={days}": api("GET", f"{path}?horizon_days={days}")
           for path in ("/dashboard", family_path + "/dashboard") for days in (30, 90)},
    }


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        database = Path(directory) / "synthetic.sqlite"
        migrate(database)
        provision(database, "sample", PASSWORD)
        now = datetime.fromisoformat(DAY).replace(tzinfo=UTC).timestamp()
        with TestClient(create_app(database, clock=lambda: now)) as client:
            report = sample(client)
    (ROOT / "frontend/public/sample-demo.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
