"""Owner-only dashboard assembled from recorded balances, settlements and forecasts."""

from collections import defaultdict
from datetime import UTC, date, datetime
from typing import Literal

from fastapi import APIRouter, Depends

from .storage import begin_snapshot
from .forecast import make_forecast
from .impact import recurring
from .asset_groups import groups
from .inventory import BALANCE_STALE_DAYS, INSTRUMENTS, INFLOWS, PAYOUTS

ASSETS = {"account", "asset", "investment"}
VALUED = ASSETS | {"liability"}


def recent_months(day):
    index = day.year * 12 + day.month - 1
    return [f"{year:04d}-{month + 1:02d}" for year, month in
            (divmod(value, 12) for value in range(index - 11, index + 1))]


def net_worth(rows):
    assets = sum(row["amount_paise"] or 0 for row in rows if row["category"] in ASSETS)
    debt = sum(row["amount_paise"] or 0 for row in rows if row["category"] == "liability")
    known = sum(row["amount_paise"] is not None for row in rows)
    return {"assets_paise": assets if known else None, "liabilities_paise": debt if known else None,
            "net_worth_paise": assets - debt if known else None, "known_count": known}


def monthly_flows(rows, months):
    totals = {month: {"month": month, "income_paise": 0, "passive_paise": 0, "outflows_paise": 0,
                      "surplus_paise": 0, "recorded_count": 0, "unknown_payout_splits": 0,
                      "outflow_breakdown": {}} for month in months}
    for row in rows:
        month = totals.get(row["settled_on"][:7])
        if month is None:
            continue
        month["recorded_count"] += 1
        kind, amount = row["kind"], row["amount_paise"]
        if kind in PAYOUTS and row["interest_paise"] is None:
            month["unknown_payout_splits"] += 1
        if kind == "passive_income" or kind in PAYOUTS:
            income = amount if kind == "passive_income" else row["interest_paise"] or 0
            month["passive_paise"] += income
            month["income_paise"] += income
        elif kind == "earned_income":
            month["income_paise"] += amount
        elif kind not in INFLOWS and kind != "transfer_out":
            month["outflows_paise"] += amount
            group = row["instrument_kind"] if kind == "bill" else kind
            breakdown = month["outflow_breakdown"]
            breakdown[group] = breakdown.get(group, 0) + amount
        month["surplus_paise"] = month["income_paise"] - month["outflows_paise"]
    return list(totals.values())


def assemble_dashboard(connection, owner, day, horizon):
    as_of = day.isoformat()
    months = recent_months(day)
    records = [dict(row) for row in connection.exec_driver_sql(
        INSTRUMENTS + " WHERE i.owner_id = ? AND NOT i.archived ORDER BY i.label, i.id",
        (as_of, owner),
    ).mappings()]
    items = [row for row in records if row["category"] in VALUED]
    valuations = defaultdict(list)
    for row in connection.exec_driver_sql(
        "SELECT v.*, i.category FROM valuation v JOIN instrument i ON i.id = v.instrument_id "
        "WHERE i.owner_id = ? AND NOT i.archived AND v.observed_on BETWEEN ? AND ? "
        "ORDER BY v.observed_on, v.id",
        (owner, months[0] + "-01", as_of),
    ).mappings():
        valuations[row["instrument_id"]].append(dict(row))
    cash_rows = [dict(row) for row in connection.exec_driver_sql(
        "SELECT e.instrument_id, e.label, e.kind, i.kind AS instrument_kind, s.id, s.settled_on, "
        "s.amount_paise, s.interest_paise, s.principal_paise "
        "FROM cash_settlement s JOIN cash_event e ON e.id = s.event_id "
        "JOIN instrument i ON i.id = e.instrument_id WHERE i.owner_id = ? AND s.settled_on BETWEEN ? AND ? "
        "ORDER BY s.settled_on, s.id", (owner, months[0] + "-01", as_of),
    ).mappings()]
    recorded_by_item = defaultdict(list)
    for row in cash_rows:
        recorded_by_item[row["instrument_id"]].append(row)
    observations_by_month = defaultdict(dict)
    for item in items:
        for observation in valuations[item["id"]]:
            observations_by_month[observation["observed_on"][:7]][item["id"]] = observation
    history = []
    for month in months:
        observations = list(observations_by_month[month].values())
        history.append({"month": month, "observed_on": max((row["observed_on"] for row in observations), default=None),
                        **net_worth(observations), "missing_count": len(items) - sum(
                            row["amount_paise"] is not None for row in observations)})
    forecast = make_forecast(connection, owner, day, horizon)
    loan_details = {row["instrument_id"]: row for row in forecast["loan_revisions"]}
    movement_by_item = defaultdict(list)
    for row in forecast["series"]:
        for event in row["events"]:
            movement_by_item[event["instrument_id"]].append({"date": row["date"], **event})
    totals = net_worth(items)
    current = {**totals, "missing_count": len(items) - totals["known_count"]}
    for item in items:
        balance, limit, cost = (item[key] for key in ("amount_paise", "credit_limit_paise", "cost_basis_paise"))
        item.pop("notes")
        item["available_credit_paise"] = max(0, limit - balance) if limit is not None and balance is not None else None
        item["unrealized_gain_paise"] = balance - cost if balance is not None and cost is not None else None
        item["value_status"] = ("missing" if balance is None else
                                "stale" if (day - date.fromisoformat(item["observed_on"])).days > BALANCE_STALE_DAYS else "recorded")
        item["valuations"] = valuations[item["id"]]
        item["recorded_activity"] = recorded_by_item[item["id"]]
        item["upcoming"] = movement_by_item[item["id"]]
        terms = loan_details.get(item["id"], {}).get("current_rate") or {}
        item["annual_percent"] = terms.get("annual_percent")
        preview = terms.get("repayment") or {}
        item["estimated_emi_paise"] = preview.get("emi_paise") if preview.get("status") == "illustrative" else None
    components = groups(connection, owner, records)
    parents = {part: group["asset_id"] for group in components for part in group["part_ids"]}
    nodes = []
    for row in records:
        key = row["id"]
        last = recorded_by_item[key][-1] if recorded_by_item[key] else None
        upcoming = movement_by_item[key]
        nodes.append({
            "id": key, "label": row["label"], "category": row["category"], "kind": row["kind"],
            "parent": parents.get(key), "amount_paise": row["amount_paise"], "observed_on": row["observed_on"],
            "target_paise": row["target_paise"], "target_date": row["target_date"],
            "last": {"date": last["settled_on"], "label": last["label"],
                     "cash": last["amount_paise"] * (1 if last["kind"] in INFLOWS else -1)} if last else None,
            "next": {"date": upcoming[0]["due_on"], "label": upcoming[0]["label"],
                     "cash": upcoming[0]["cash_paise"], "certainty": upcoming[0]["certainty"]} if upcoming else None,
        })
    return {"map_records": nodes, "scope": "individual", "currency": "INR", "as_of": as_of, "current": current,
            "history": history, "monthly_cash_flow": monthly_flows(cash_rows, months),
            "components": components, "items": items, "forecast": forecast, "recurring": recurring(connection, owner, forecast),
            "recent": [{"label": row["label"], "date": row["settled_on"], "id": row["id"],
                        "cash_paise": row["amount_paise"] * (1 if row["kind"] in INFLOWS else -1)}
                       for row in reversed(cash_rows[-6:])]}


def dashboard_router(engine, identity, clock):
    router = APIRouter(prefix="/api/v1", tags=["Dashboard"])

    @router.get("/dashboard")
    def dashboard(horizon_days: Literal["30", "90"] = "30", user=Depends(identity)):
        day = datetime.fromtimestamp(clock(), UTC).date()
        with engine.connect() as connection:
            begin_snapshot(connection)
            return assemble_dashboard(connection, user["id"], day, int(horizon_days))

    return router
