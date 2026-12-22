"""Transient comparisons over one authorized personal forecast snapshot."""
from calendar import monthrange
from datetime import date, timedelta
import hashlib
import json
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict

from .calendar_planning import scheduled_dates
from .inventory import PositiveMoney


class Scenario(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: str
    kind: Literal["income_interruption", "recurring_expense"]
    starts_on: date
    ends_on: date
    source_id: str | None = None
    amount_paise: PositiveMoney | None = None


class Source(BaseModel):
    id: str
    label: str
    first_due: str
    count: int


class Inputs(BaseModel):
    as_of: date
    through: date
    revision: str
    sources: list[Source]


class Point(BaseModel):
    date: str
    baseline_paise: int | None
    scenario_paise: int | None
    difference_paise: int
    impact_paise: int


class Gap(BaseModel):
    date: str
    amount_paise: int


class Comparison(BaseModel):
    assumptions: Scenario
    baseline_gap: Gap | None
    first_gap: Gap | None
    baseline_minimum_paise: int | None
    minimum_paise: int | None
    series: list[Point]
    missing_inputs: list[dict]
    rule_versions: list[dict]


def snapshot(db, owner, day, forecast):
    year, month = divmod(day.month - 1 + 6, 12)
    year += day.year
    month += 1
    end = date(year, month, min(day.day, monthrange(year, month)[1])) - timedelta(days=1)
    streams = {}
    base = forecast(db, owner, day, (end-day).days, streams)
    revision = hashlib.sha256(json.dumps([owner, base, streams], sort_keys=True, default=str).encode()).hexdigest()
    sources = [Source(id=key, label=values[0]["label"], first_due=min(v["due_on"] for v in values),
                      count=len(values)) for key, values in sorted(streams.items())]
    inputs = Inputs(as_of=day, through=end, revision=revision, sources=sources)
    return inputs, base, streams


def compare(body, inputs, base, streams):
    if inputs.revision != body.revision:
        raise HTTPException(409)
    if not inputs.as_of <= body.starts_on <= body.ends_on <= inputs.through:
        raise HTTPException(422)
    impacts = {}
    if body.kind == "income_interruption":
        if body.source_id not in streams or body.amount_paise is not None:
            raise HTTPException(422)
        for event in streams[body.source_id]:
            due = event["due_on"]
            if body.starts_on.isoformat() <= due <= body.ends_on.isoformat():
                impacts[due] = impacts.get(due, 0) - event["remaining_paise"]
        if not impacts:
            raise HTTPException(422)
    else:
        if body.source_id is not None or body.amount_paise is None:
            raise HTTPException(422)
        impacts = {d.isoformat(): -body.amount_paise
                   for d in scheduled_dates(body.starts_on, None, body.ends_on, "monthly")}

    cash = low = base_low = base["starting_cash_paise"]
    gap = Gap(date=base["as_of"], amount_paise=-cash) if cash is not None and cash < 0 else None
    balances = {row["date"]: row["available_cash_paise"] for row in base["series"]}
    delta = 0
    points = []
    for day in sorted(set(balances) | set(impacts) | {base["as_of"], inputs.through.isoformat()}):
        cash = balances.get(day, cash)
        impact = impacts.get(day, 0)
        delta += impact
        projected = None
        if cash is not None:
            projected = cash + delta
            low = min(low, projected)
            base_low = min(base_low, cash)
            if projected < 0 and gap is None:
                gap = Gap(date=day, amount_paise=-projected)
        points.append(Point(date=day, baseline_paise=cash, scenario_paise=projected,
                            difference_paise=delta, impact_paise=impact))
    return Comparison(assumptions=body, baseline_gap=base["first_gap"], first_gap=gap,
                      baseline_minimum_paise=base_low, minimum_paise=low, series=points,
                      missing_inputs=base["missing_inputs"], rule_versions=base["rule_versions"])
