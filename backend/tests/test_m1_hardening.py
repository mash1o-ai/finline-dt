"""M1 data integrity, dated queries and calendar query budgets."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from statistics import median
from time import perf_counter

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.engine import Engine

from app.calendar_planning import scheduled_dates
from app.main import create_app
from app.storage import engine_for, migrate, provision

PASSWORD = "synthetic hardening fixture"


@pytest.fixture
def workspace(tmp_path):
    database = tmp_path / "hardening.sqlite"
    migrate(database)
    for account in ("owner", "member"):
        provision(database, account, PASSWORD)
    now = [datetime(2027, 2, 11, tzinfo=UTC).timestamp()]
    app = create_app(database, clock=lambda: now[0])
    with TestClient(app) as owner, TestClient(app) as member:
        for client, username in ((owner, "owner"), (member, "member")):
            sign_in = client.post("/api/v1/auth/session", json={"username": username, "password": PASSWORD})
            assert sign_in.status_code == 200
            client.headers["X-CSRF-Token"] = sign_in.json()["csrf_token"]
        yield app, owner, member, database


def new_item(client, label, category="account"):
    response = client.post("/api/v1/instruments", json={"label": label, "category": category, "kind": label})
    assert response.status_code == 201, response.text
    return response.json()


def new_event(client, instrument, kind, amount, due, label=None):
    response = client.post(f"/api/v1/instruments/{instrument['id']}/events", json={
        "label": label or kind, "kind": kind, "gross_paise": amount, "due_on": due, "certainty": "confirmed",
    })
    assert response.status_code == 201, response.text
    return response.json()


def settlement_path(occurrence):
    return f"/api/v1/occurrences/{occurrence['id']}/settlements"


def test_historical_occurrence_only_reflects_payments_and_cancellation_as_of_date(workspace):
    _, owner, _, _ = workspace
    bill = new_event(owner, new_item(owner, "Bill"), "bill", 500_000, "2027-02-08")
    paid = owner.post(settlement_path(bill), headers={"Idempotency-Key": "part"}, json={
        "revision": bill["revision"], "amount_paise": 300_000, "settled_on": "2027-02-09",
    })
    assert paid.status_code == 201
    assert owner.post(f"/api/v1/occurrences/{bill['id']}/cancel").status_code == 204
    before_payment = owner.get("/api/v1/occurrences", params={"as_of": "2027-02-08"}).json()[0]
    assert (before_payment["status"], before_payment["remaining_paise"], before_payment["settled_paise"]) == (
        "expected", 500_000, 0,
    )
    before_cancellation = owner.get("/api/v1/occurrences", params={"as_of": "2027-02-10"}).json()[0]
    assert before_cancellation["status"] == "partial"
    assert before_cancellation["overdue"]
    assert before_cancellation["remaining_paise"] == 200_000
    today = owner.get("/api/v1/occurrences").json()[0]
    assert (today["status"], today["remaining_paise"], today["settled_paise"]) == ("cancelled", 0, 300_000)


def test_competing_payments_keep_a_single_ledger_entry(workspace):
    app, owner, _, _ = workspace
    bill = new_event(owner, new_item(owner, "Bill"), "bill", 500_000, "2027-02-12")
    payload = {"revision": bill["revision"], "amount_paise": 300_000, "settled_on": "2027-02-11"}
    with TestClient(app, cookies=dict(owner.cookies), headers=dict(owner.headers)) as second:
        with ThreadPoolExecutor(max_workers=2) as pool:
            pending = [
                pool.submit(client.post, settlement_path(bill), json=payload, headers={"Idempotency-Key": key})
                for client, key in ((owner, "first"), (second, "second"))
            ]
            responses = [request.result(timeout=15) for request in pending]
    assert sorted(response.status_code for response in responses) == [201, 409]
    winning_key = "first" if responses[0].status_code == 201 else "second"
    retried = owner.post(settlement_path(bill), json=payload, headers={"Idempotency-Key": winning_key})
    assert retried.status_code == 201
    occurrence = owner.get("/api/v1/occurrences").json()[0]
    assert len(occurrence["settlements"]) == 1
    assert occurrence["settled_paise"] == 300_000
    assert occurrence["remaining_paise"] == 200_000


@pytest.mark.parametrize(
    ("start", "after", "through", "frequency", "expected"),
    [
        ("2028-01-31", None, "2028-03-31", "monthly", ["2028-01-31", "2028-02-29", "2028-03-31"]),
        ("2028-02-29", "2031-02-28", "2032-02-29", "yearly", ["2032-02-29"]),
        ("2027-02-04", "2027-02-11", "2027-02-18", "weekly", ["2027-02-18"]),
    ],
)
def test_recurrence_preserves_original_anchor_after_short_periods(start, after, through, frequency, expected):
    start_day = datetime.fromisoformat(start).date()
    cutoff = datetime.fromisoformat(after).date() if after else None
    end = datetime.fromisoformat(through).date()
    assert [d.isoformat() for d in scheduled_dates(start_day, cutoff, end, frequency)] == expected


def test_priority_uses_later_eligible_cash_without_stealing_earlier_cash(workspace):
    _, owner, _, _ = workspace
    instrument = new_item(owner, "Cash")
    income = new_event(owner, instrument, "passive_income", 500_000, "2027-02-16")
    early = new_event(owner, instrument, "bill", 200_000, "2027-02-13", "Early bill")
    late = new_event(owner, instrument, "bill", 300_000, "2027-02-18", "Priority bill")
    receipt = owner.post(settlement_path(income), headers={"Idempotency-Key": "early-cash"}, json={
        "revision": income["revision"], "amount_paise": 200_000, "settled_on": "2027-02-11",
    })
    assert receipt.status_code == 201
    for bill, amount, priority in ((late, 300_000, 1), (early, 200_000, 100)):
        response = owner.put(f"/api/v1/occurrences/{bill['id']}/allocations", json={
            "revision": bill["revision"], "priority": priority,
            "assignments": [{"income_id": income["id"], "requested_paise": amount}],
        })
        assert response.status_code == 200
        assert response.json()["gap_paise"] == 0
    actual = owner.get("/api/v1/inventory/summary").json()
    assert actual["cash_received_paise"] == actual["passive_income_paise"] == 200_000


def test_archived_grant_does_not_return_when_item_is_restored(workspace):
    _, owner, member, _ = workspace
    family = owner.post("/api/v1/families", json={"name": "Synthetic family"}).json()["id"]
    invitation = owner.post(f"/api/v1/families/{family}/invitations", json={"username": "member"}).json()["id"]
    assert member.post(f"/api/v1/invitations/{invitation}/accept").status_code == 200
    item = new_item(owner, "Private account")
    path = f"/api/v1/instruments/{item['id']}"
    grant = f"/api/v1/families/{family}/grants/{item['id']}"
    shared = f"/api/v1/families/{family}/shared-items"
    assert owner.put(grant, json=owner.get(grant).json()).status_code == 200
    assert len(member.get(shared).json()) == 1
    archived = owner.patch(path, json={**item, "archived": True})
    assert archived.status_code == 200
    assert member.get(shared).json() == []
    restored = owner.patch(path, json={**archived.json(), "archived": False})
    assert restored.status_code == 200
    assert member.get(shared).json() == []
    assert owner.get(path).json()["archived"] is False


def seed_calendar(database, count):
    engine = engine_for(database)
    try:
        with engine.begin() as conn:
            for user, instrument in (("owner", "test-bills"), ("member", "private-bills")):
                account = conn.exec_driver_sql("SELECT id FROM account WHERE username = ?", (user,)).scalar_one()
                conn.exec_driver_sql(
                    "INSERT INTO instrument (id, owner_id, label, category, kind, notes) "
                    "VALUES (?, ?, 'Bills', 'bill', 'Synthetic', '')", (instrument, account),
                )
            rows = [(f"bill-{index}", "test-bills") for index in range(count)] + [("private", "private-bills")]
            conn.exec_driver_sql(
                "INSERT INTO cash_event (id, instrument_id, label, kind, due_on, gross_paise, credit_paise) "
                "VALUES (?, ?, 'Load fixture', 'bill', '2027-02-16', 100000, 0)", rows,
            )
            conn.exec_driver_sql(
                "INSERT INTO cash_settlement (id, event_id, request_key, settled_on, amount_paise) "
                "VALUES (?, ?, 'one', '2027-02-10', 25000)",
                [(f"receipt-{event_id}", event_id) for event_id, _ in rows],
            )
            conn.exec_driver_sql(
                "INSERT INTO cash_settlement (id, event_id, request_key, settled_on, amount_paise) "
                "VALUES ('future-payment', 'bill-0', 'two', '2027-02-13', 10000)",
            )
    finally:
        engine.dispose()


@pytest.mark.parametrize("route", ["/occurrences", "/reminders"])
def test_large_calendar_read_has_bounded_selects(workspace, route):
    _, owner, _, database = workspace
    count = 1_000
    seed_calendar(database, count)
    selects = []

    def measure(_conn, _cursor, statement, _parameters, _context, _executemany):
        if statement.lstrip().upper().startswith("SELECT"):
            selects[-1] += 1

    timings = []
    event.listen(Engine, "before_cursor_execute", measure)
    try:
        for _ in range(5):
            selects.append(0)
            start = perf_counter()
            result = owner.get("/api/v1" + route)
            timings.append((perf_counter() - start) * 1000)
            assert result.status_code == 200, result.text
            rows = result.json()
            assert len(rows) == count
            assert all(row["remaining_paise"] == 75_000 and row["id"] != "private" for row in rows)
            if route == "/occurrences":
                assert all(len(row["settlements"]) == 1 for row in rows)
    finally:
        event.remove(Engine, "before_cursor_execute", measure)
    print(f"{route}: {count} records, SELECTs={selects}, median {median(timings):.1f} ms")
    assert max(selects) <= 3


def test_guided_card_retry_and_edit_keep_one_unpaid_amount(workspace):
    _, owner, _, _ = workspace
    account = new_item(owner, "Savings")
    assert owner.post(f"/api/v1/instruments/{account['id']}/valuations", json={
        "observed_on": "2027-02-11", "amount_paise": 800_000,
    }).status_code == 201
    item = new_item(owner, "Credit card", "liability")
    route = f"/api/v1/instruments/{item['id']}/events?prevent_duplicate=true"
    body = {"label": "Card payment", "kind": "debt_payment", "due_on": "2027-02-14",
            "gross_paise": 1_000_000, "certainty": "confirmed"}
    saved = owner.post(route, json=body, headers={"Idempotency-Key": "card-statement"})
    assert saved.status_code == 201
    bill = saved.json()
    assert owner.post(route, json=body, headers={"Idempotency-Key": "card-statement"}).json()["id"] == bill["id"]
    assert owner.post(route, json=body, headers={"Idempotency-Key": "another-key"}).status_code == 409
    paid = owner.post(settlement_path(bill), json={"revision": bill["revision"], "amount_paise": 300_000,
                      "settled_on": "2027-02-11"}, headers={"Idempotency-Key": "partial"})
    assert paid.status_code == 201
    edit = owner.patch(f"/api/v1/inventory/events/{bill['id']}", json={
        **body, "revision": bill["revision"] + 1, "due_on": "2027-02-15",
    })
    assert edit.status_code == 200
    row, = owner.get("/api/v1/forecast").json()["series"]
    movement, = row["events"]
    assert (movement["id"], row["date"], movement["cash_paise"]) == (bill["id"], "2027-02-15", -700_000)
    assert edit.json()["settled_paise"] == 300_000


def test_cashoutlook_uses_maturity_principal_and_flags_estimated_receipts(workspace):
    _, owner, _, _ = workspace
    account = new_item(owner, "Cash")
    assert owner.post(f"/api/v1/instruments/{account['id']}/valuations", json={
        "observed_on": "2026-10-01", "amount_paise": 50_000,
    }).status_code == 201
    deposit = new_item(owner, "Fixed deposit", "investment")
    body = {"label": "FD maturity", "kind": "fd_maturity", "due_on": "2027-02-12", "gross_paise": 10_500_000,
            "expected_interest_paise": 500_000, "certainty": "estimated"}
    maturity = owner.post(f"/api/v1/instruments/{deposit['id']}/events", json=body).json()
    new_event(owner, new_item(owner, "Bill", "bill"), "bill", 800_000, "2027-02-12")
    near = owner.get("/api/v1/forecast?horizon_days=30").json()
    full = owner.get("/api/v1/forecast?horizon_days=90").json()
    assert near["series"] == full["series"]
    assert near["first_gap"] is None
    assert near["first_gap_before_estimated_receipts"]["amount_paise"] == 750_000
    assert any(flag["code"] == "stale_opening_balance" for flag in near["missing_inputs"])
    movement = next(row for row in near["series"][0]["events"] if row["id"] == maturity["id"])
    assert (movement["income_paise"], movement["returned_principal_paise"]) == (500_000, 10_000_000)
    changed = owner.patch(f"/api/v1/inventory/events/{maturity['id']}", json={
        **body, "revision": maturity["revision"], "expected_interest_paise": None, "certainty": "confirmed",
    })
    assert changed.status_code == 200
    report = owner.get("/api/v1/forecast").json()
    movement = next(row for row in report["series"][0]["events"] if row["id"] == maturity["id"])
    assert movement["income_paise"] is None and movement["cash_paise"] == 10_500_000
    assert report["first_gap_before_estimated_receipts"] is None


def test_confirmed_classified_chit_payout_funds_only_income_and_keeps_instalment(workspace):
    _, owner, member, _ = workspace
    chit = new_item(owner, "Chit fund", "investment")
    plan = {"instrument_id": chit["id"], "kind": "chit_instalment", "label": "Chit instalment",
            "starts_on": "2027-02-15", "frequency": "monthly", "gross_paise": 800_000,
            "credit_paise": 50_000, "certainty": "confirmed"}
    route = "/api/v1/commitments?prevent_duplicate=true"
    first = owner.post(route, json=plan, headers={"Idempotency-Key": "chit-plan"})
    assert first.status_code == 201
    assert owner.post(route, json=plan, headers={"Idempotency-Key": "chit-plan"}).json() == first.json()
    assert owner.post(route, json=plan).status_code == 409
    event = {"label": "Chit payout", "kind": "chit_payout", "gross_paise": 7_500_000,
             "expected_interest_paise": 500_000, "due_on": "2027-02-12", "certainty": "estimated"}
    response = owner.post(f"/api/v1/instruments/{chit['id']}/events", json=event)
    assert response.status_code == 201
    payout = response.json()
    bill = next(row for row in owner.get("/api/v1/occurrences").json() if row["kind"] == "chit_instalment")
    assignment = owner.put(f"/api/v1/occurrences/{bill['id']}/allocations", json={
        "revision": bill["revision"], "priority": 1,
        "assignments": [{"income_id": payout["id"], "requested_paise": 750_000}],
    })
    assert assignment.status_code == 200, assignment.text
    assert assignment.json()["covered_paise"] == 0
    assert owner.patch(f"/api/v1/inventory/events/{payout['id']}", json={
        **event, "revision": payout["revision"], "certainty": "confirmed",
    }).status_code == 200
    allocations = owner.get("/api/v1/income-allocations").json()
    updated = next(row for row in allocations if row["bill_id"] == bill["id"])
    assert (updated["covered_paise"], updated["gap_paise"]) == (500_000, 250_000)
    assert all(row["remaining_paise"] == 750_000 for row in owner.get("/api/v1/occurrences").json()
               if row["kind"] == "chit_instalment")
    assert member.get("/api/v1/income-allocations").json() == []
