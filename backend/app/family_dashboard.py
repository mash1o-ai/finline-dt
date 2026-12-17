"""Family reports derived from current grants and canonical planning records."""

import json
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends

from .dashboard import VALUED, net_worth, recent_months
from .families import family_scope
from .family_planning import JOINT, assemble_plan
from .inventory import ACTIVE_GRANT_FILTER, ACTIVE_GRANT_JOINS, authorized_shared_items


def family_report(connection, family, actor, day, horizon):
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
        "SELECT h.record_id, h.action, h.details FROM family_plan_history h JOIN family_plan_record r "
        "ON r.id = h.record_id WHERE r.family_id = ? AND r.kind IN ('asset','account','liability') "
        "AND h.action IN ('created','updated') ORDER BY h.id", (family_id,),
    ).mappings():
        fields = json.loads(row["details"])
        observation = fields["after"] if row["action"] == "updated" else fields
        observe(("joint", row["record_id"]), joint_records[row["record_id"]]["kind"],
                observation["amount_paise"], observation["observed_on"])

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
        "SELECT h.changed_at, h.details FROM family_plan_history h JOIN family_plan_record r "
        "ON r.id = h.record_id WHERE r.family_id = ? AND h.action = 'payment_recorded'", (family_id,),
    ).mappings():
        month = datetime.fromtimestamp(row["changed_at"], UTC).strftime("%Y-%m")
        payments_by_month[month] += json.loads(row["details"])["amount_paise"]
    recorded_activity = [{"month": month, "received_paise": received_by_month.get(month),
                          "payments_paise": payments_by_month.get(month)} for month in months]
    return {"scope": "family", "family": {"id": family_id, "name": family["name"]}, "currency": "INR",
            "as_of": as_of, "horizon_days": horizon, "positions": current,
            "current": {**totals, "missing_count": len(valued) - totals["known_count"]}, "history": historical,
            "bills": bills, "goals": goals, "projection": projection, "recorded_activity": recorded_activity,
            "first_gap": next((row for row in projection if row["projected_gap_paise"]), None),
            "reminders": [row for row in bills if row["due_on"] <= reminder_end]}


def family_dashboard_router(engine, identity, clock):
    router = APIRouter(prefix="/api/v1/families", tags=["Family dashboard"])

    @router.get("/{family_id}/dashboard")
    def dashboard(family_id: str, horizon_days: Literal["30", "90"] = "30", user=Depends(identity)):
        with engine.connect() as connection:
            connection.exec_driver_sql("BEGIN")
            family = family_scope(connection, family_id, user["id"])
            day = datetime.fromtimestamp(clock(), UTC).date()
            return family_report(connection, family, user["id"], day, int(horizon_days))

    return router
