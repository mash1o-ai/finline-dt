"""Explicit, private example records for an empty personal ledger."""

from datetime import timedelta
from uuid import uuid4

from .asset_groups import attach
from .calendar_planning import HORIZON_DAYS, materialize
from .forecast import LoanPlan, loan_operations


def load_examples(db, owner, today, clock):
    first = today.replace(day=1)
    for _ in range(3):
        first = (first - timedelta(days=1)).replace(day=1)

    def item(label, category, kind, value=None, parent=None):
        iid = uuid4().hex
        db.exec_driver_sql(
            "INSERT INTO instrument (id,owner_id,label,category,kind,notes) VALUES (?,?,?,?,?,?)",
            (iid, owner, "Demo · " + label, category, kind, "Illustrative data only."),
        )
        if parent:
            attach(db, owner, parent, iid)
        if value is not None:
            for day, amount in [(first, value), (today, value)]:
                db.exec_driver_sql("INSERT INTO valuation (instrument_id,observed_on,amount_paise) VALUES (?,?,?)",
                                   (iid, day.isoformat(), amount * 100))
        return iid

    def monthly(label, category, kind, event, price, parent=None):
        iid = item(label, category, kind, parent=parent)
        db.exec_driver_sql(
            "INSERT INTO commitment (id,instrument_id,label,kind,frequency,starts_on,gross_paise,credit_paise,certainty) "
            "VALUES (?,?,?,?,'monthly',?,?,0,'confirmed')",
            (uuid4().hex, iid, "Demo · " + label, event, first.isoformat(), price * 100),
        )

    item("Savings", "account", "Savings account", 125000)
    home = item("Rental flat", "asset", "Property", 3800000)
    car = item("Family car", "asset", "Vehicle", 450000)
    item("Retirement", "investment", "NPS", 400000)
    item("Equity portfolio", "investment", "Stock", 240000)
    item("Term deposit", "investment", "Fixed deposit", 200000)
    monthly("Salary", "income", "Salary", "earned_income", 75000)
    monthly("Rent received", "income", "Rent", "passive_income", 20000, home)
    monthly("Rent paid", "bill", "Rent paid", "bill", 18000)
    monthly("Groceries", "bill", "Household expense", "bill", 8500)
    monthly("Streaming", "bill", "OTT subscription", "bill", 499)
    monthly("Phone", "bill", "Mobile recharge", "bill", 399)
    monthly("Tax instalment", "bill", "Income tax", "bill", 4000)
    goal = item("Trip to Kerala", "goal", "Travel")
    db.exec_driver_sql("UPDATE instrument SET target_paise=?,target_date=? WHERE id=?",
                       (8000000, (today + timedelta(days=180)).isoformat(), goal))
    monthly("Upkeep", "bill", "Maintenance", "bill", 2500, home)
    for label, kind, price, days, parent in [
        ("Car policy", "Vehicle insurance", 18000, 22, car),
        ("Home policy", "Home insurance", 12000, 48, home),
        ("Health cover", "Health insurance", 24000, 75, None),
    ]:
        iid = item(label, "insurance", kind, parent=parent)
        db.exec_driver_sql(
            "INSERT INTO commitment (id,instrument_id,label,kind,frequency,starts_on,gross_paise,credit_paise,certainty) "
            "VALUES (?,?,?,'bill','yearly',?,?,0,'confirmed')",
            (uuid4().hex, iid, "Demo · " + label, (today + timedelta(days=days)).isoformat(), price * 100),
        )
    materialize(db, owner, today + timedelta(days=HORIZON_DAYS))
    for event in db.exec_driver_sql(
        "SELECT e.id,e.due_on,e.gross_paise FROM cash_event e JOIN instrument i ON e.instrument_id=i.id "
        "WHERE i.owner_id=? AND e.due_on<=?", (owner, today.isoformat()),
    ).all():
        db.exec_driver_sql(
            "INSERT INTO cash_settlement (id,event_id,request_key,settled_on,amount_paise) VALUES (?,?,?,?,?)",
            (uuid4().hex, event.id, uuid4().hex, event.due_on, event.gross_paise),
        )
        db.exec_driver_sql("UPDATE cash_event SET revision=revision+1 WHERE id=?", (event.id,))

    for label, price, days, parent in [("Painting", 45000, 60, home), ("Servicing", 6000, 14, car)]:
        iid = item(label, "bill", "Planned work", parent=parent)
        db.exec_driver_sql(
            "INSERT INTO cash_event (id,instrument_id,label,kind,due_on,gross_paise,credit_paise,certainty) "
            "VALUES (?,?,?,'bill',?,?,0,'estimated')",
            (uuid4().hex, iid, "Demo · " + label, (today + timedelta(days=days)).isoformat(), price * 100),
        )

    # Use the application's normal amortization and revision history.
    plan = LoanPlan(asset_id=home, label="Demo · Mortgage", kind="Home loan", rate_type="floating",
                    principal=180000000, percent="8.25", months=120, effective_on=today,
                    first_due=today + timedelta(days=10), source="Illustrative terms")
    _, apply = loan_operations(clock)
    key = uuid4().hex
    plan.approved = apply(db, plan, {"id": owner}, key)["schedule"]
    apply(db, plan, {"id": owner}, key)
