"""Family reports derived from current grants and canonical planning records."""

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends

from .storage import begin_snapshot
from .dashboard import VALUED, net_worth, recent_months
from .families import family_scope
from .family_planning import JOINT, assemble_plan
from .inventory import ACTIVE_GRANT_FILTER, ACTIVE_GRANT_JOINS, authorized_shared_items


def family_report(connection, family, actor, day, horizon, include_map=False):
    family_id, as_of = family["id"], day.isoformat()
    plan = assemble_plan(connection, family_id, actor, as_of)
    linked = set(connection.exec_driver_sql(
        "SELECT instrument_id FROM family_plan_link WHERE family_id = ?", (family_id,),
    ).scalars())
    grants = [row for row in authorized_shared_items(connection, family_id, as_of) if row["id"] not in linked]
    # Use separate namespaces for canonical records and personal items.
    current, history = [], defaultdict(dict)

    def observe(key, category, amount, observed):
        if observed is None or observed > as_of:
            return
        bucket = history[observed[:7]]
        previous = bucket.get(key)
        if previous is None or observed >= previous["observed_on"]:
            bucket[key] = {"category": category, "amount_paise": amount, "observed_on": observed}

    def position(label, category, amount, observed, canonical):
        return {"label": label, "category": category, "amount_paise": amount, "observed_on": observed,
                "source": "joint record" if canonical else "shared balance"}

    months = recent_months(day)
    for row in connection.exec_driver_sql(
        "SELECT v.instrument_id, v.amount_paise, v.observed_on, i.category FROM valuation v "
        "JOIN instrument i ON i.id = v.instrument_id" + ACTIVE_GRANT_JOINS + " WHERE " + ACTIVE_GRANT_FILTER +
        " AND g.include_history AND v.observed_on BETWEEN ? AND ? AND NOT EXISTS ("
        "SELECT 1 FROM family_plan_link l WHERE l.family_id = g.family_id AND l.instrument_id = i.id) "
        "ORDER BY v.observed_on, v.id", (family_id, months[0] + "-01", as_of),
    ).mappings():
        if row["category"] in VALUED:
            observe(("private", row["instrument_id"]), row["category"], row["amount_paise"], row["observed_on"])

    for row in grants:
        current.append(position(row["label"], row["category"], row["amount_paise"], row["observed_on"], False))

    joint_records = {row["id"]: row for row in plan["records"] if row["kind"] in JOINT}
    for row in connection.exec_driver_sql(
        "SELECT b.record_id, b.day, b.amount_paise FROM family_balance_day b "
        "JOIN family_plan_record r ON r.id = b.record_id WHERE r.family_id = ? AND b.day BETWEEN ? AND ? "
        "ORDER BY b.day", (family_id, months[0] + "-01", as_of),
    ).mappings():
        observe(("joint", row["record_id"]), joint_records[row["record_id"]]["kind"], row["amount_paise"], row["day"])

    for row in joint_records.values():
        current.append(position(row["label"], row["kind"], row["amount_paise"], row["observed_on"], True))
        observe(("joint", row["id"]), row["kind"], row["amount_paise"], row["observed_on"])

    valued = [row for row in current if row["category"] in VALUED]
    historical = []
    for month in months:
        balances = list(history[month].values())
        totals = net_worth(balances)
        historical.append({"month": month, **totals, "missing_count": len(valued) - totals["known_count"]})

    end = (day + timedelta(days=horizon)).isoformat()
    bill_fields = ("id", "label", "payer", "due_on", "amount_paise", "paid_paise", "received_paise",
                   "eligible_pledged_paise", "received_gap_paise", "projected_gap_paise")
    bills = [{field: row[field] for field in bill_fields} for row in plan["records"]
             if row["kind"] == "bill" and row["due_on"] <= end and row["paid_paise"] < row["amount_paise"]]
    goals = [{field: row[field] for field in bill_fields if field not in {"payer", "paid_paise"}}
             for row in plan["records"] if row["kind"] == "goal"]
    daily = defaultdict(int)
    for row in bills:
        daily[max(as_of, row["due_on"])] += row["projected_gap_paise"]
    projection = [{"date": date, "projected_gap_paise": gap} for date, gap in sorted(daily.items())]
    reminder_end = (day + timedelta(days=7)).isoformat()
    totals = net_worth(valued)
    received_by_month = defaultdict(int)
    payments_by_month = defaultdict(int)
    for row in plan["records"]:
        for contribution in row.get("contributions", []):
            if contribution["received_on"] and contribution["status"] == "received":
                received_by_month[contribution["received_on"][:7]] += contribution["amount_paise"]
    for row in connection.exec_driver_sql(
        "SELECT p.day, p.amount_paise FROM family_payment_day p JOIN family_plan_record r "
        "ON r.id = p.record_id WHERE r.family_id = ? AND p.day BETWEEN ? AND ?",
        (family_id, months[0] + "-01", as_of),
    ).mappings():
        payments_by_month[row["day"][:7]] += row["amount_paise"]
    recorded_activity = [{"month": month, "received_paise": received_by_month.get(month),
                          "payments_paise": payments_by_month.get(month)} for month in months]
    report = {"scope": "family", "family": {"id": family_id, "name": family["name"]}, "currency": "INR",
            "as_of": as_of, "horizon_days": horizon, "positions": current,
            "current": {**totals, "missing_count": len(valued) - totals["known_count"]}, "history": historical,
            "bills": bills, "goals": goals, "projection": projection, "recorded_activity": recorded_activity,
            "first_gap": next((row for row in projection if row["projected_gap_paise"]), None),
            "reminders": [row for row in bills if row["due_on"] <= reminder_end]}

    if include_map:
        # Only existing grant projection fields. Never expose personal IDs, links, schedules or notes.
        branches = {m["account_id"]: {"name": m["username"], "records": []} for m in plan["members"]}
        for row in grants:
            branches[row["owner_id"]]["records"].append({
                key: row[key] for key in ("label", "category", "amount_paise", "observed_on")})
        household = [{"label": r["label"], "category": r["kind"], "amount_paise": r["amount_paise"],
                      "observed_on": r.get("observed_on"), "due_on": r.get("due_on")} for r in plan["records"]]
        report["branches"] = [*branches.values(), {"name": "Shared household", "records": household, "joint": True}]
    return report


def family_dashboard_router(engine, identity, clock):
    router = APIRouter(prefix="/api/v1/families", tags=["Family dashboard"])

    @router.get("/{family_id}/dashboard")
    def dashboard(family_id: str, horizon_days: Literal["30", "90"] = "30", user=Depends(identity)):
        with engine.connect() as connection:
            begin_snapshot(connection)
            family = family_scope(connection, family_id, user["id"])
            day = datetime.fromtimestamp(clock(), UTC).date()
            return family_report(connection, family, user["id"], day, int(horizon_days), include_map=True)

    return router
