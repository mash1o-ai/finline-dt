"""Deterministic effective-dated interest and contractual rate selection."""

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Annotated, Literal

from pydantic import BaseModel, Field, HttpUrl, model_validator

from .inventory import Label, Money, PositiveMoney

Rate = Annotated[Decimal, Field(ge=0, le=100, max_digits=8, decimal_places=5)]
Spread = Annotated[Decimal, Field(ge=-100, le=100, max_digits=8, decimal_places=5)]


class RuleKey(BaseModel):
    product: Label
    jurisdiction: Label


class Rule(RuleKey):
    version: Label
    starts_on: date
    ends_before: date | None = None
    annual_percent: Rate
    formula: Literal["simple_actual_365"] = "simple_actual_365"
    source_url: HttpUrl
    reviewed_on: date

    @model_validator(mode="after")
    def valid_window(self):
        if self.ends_before and self.ends_before <= self.starts_on:
            raise ValueError("An effective window must contain at least one day")
        return self


class Accrual(RuleKey):
    principal_paise: Money
    starts_on: date
    ends_before: date
    opening_on: date | None = None

    @model_validator(mode="after")
    def valid_dates(self):
        if self.ends_before <= self.starts_on or (self.opening_on and self.opening_on > self.starts_on):
            raise ValueError("Check the accrual and opening dates")
        return self


class LoanRate(RuleKey):
    contracted_percent: Rate
    as_of: date
    mode: Literal["fixed", "floating", "hybrid"]
    reset_on: date | None = None
    fixed_until: date | None = None
    spread_percent: Spread = Decimal(0)
    floor_percent: Rate = Decimal(0)
    cap_percent: Rate = Decimal(100)
    outstanding_paise: PositiveMoney | None = None
    remaining_months: int | None = Field(default=None, ge=1, le=600)
    contracted_emi_paise: PositiveMoney | None = None
    repayment_treatment: Literal["emi", "tenure", "both"] | None = None

    @model_validator(mode="after")
    def valid_bounds(self):
        if self.floor_percent > self.cap_percent:
            raise ValueError("Rate floor cannot exceed cap")
        if self.fixed_until and self.reset_on and self.reset_on < self.fixed_until:
            raise ValueError("The reset cannot precede the fixed period end")
        return self


def applicable(rules, day):
    return next((rule for rule in rules if rule.starts_on <= day and
                 (rule.ends_before is None or day < rule.ends_before)), None)


def rule_evidence(rule):
    return rule.model_dump(mode="json")


def accrue(body, rules):
    total = Decimal(0)
    segments = []
    current = body.starts_on
    while current < body.ends_before:
        lookup = body.opening_on or current
        rule = applicable(rules, lookup)
        if rule is None:
            return {"interest_paise": None, "missing_rule_on": lookup, "segments": segments}
        through = body.ends_before
        if body.opening_on is None and rule.ends_before:
            through = min(through, rule.ends_before)
        days = (through - current).days
        total += Decimal(body.principal_paise) * days * rule.annual_percent / 36500
        segments.append({"from": current, "until": through, "days": days, "rule": rule_evidence(rule)})
        current = through
    return {"interest_paise": int(total.quantize(Decimal(1), rounding=ROUND_HALF_UP)),
            "missing_rule_on": None, "segments": segments}


def loan_rate(body, rules):
    fixed = body.mode == "fixed" or (body.mode == "hybrid" and body.fixed_until and
                                     body.as_of < body.fixed_until)
    current = {"annual_percent": str(body.contracted_percent), "rule": None, "status": "contracted"}
    if fixed:
        return current
    if body.reset_on is None or (body.mode == "hybrid" and body.fixed_until is None):
        return {**current, "status": "missing_contract_terms"}
    if body.as_of < body.reset_on:
        return current
    rule = applicable(rules, body.reset_on)
    if rule is None:
        return {**current, "status": "missing_rule", "missing_rule_on": body.reset_on}
    rate = max(body.floor_percent, min(body.cap_percent, rule.annual_percent + body.spread_percent))
    return {"annual_percent": str(rate), "previous_percent": str(body.contracted_percent),
            "rule": rule_evidence(rule), "effective_on": body.reset_on, "status": "modeled"}


def repayment_preview(body, result):
    """Illustrative monthly reducing balance with interest rounded to paise each month."""
    principal = body.outstanding_paise
    months = body.remaining_months
    treatment = body.repayment_treatment
    if result["status"] not in {"contracted", "modeled"} or principal is None or treatment is None:
        return None
    rate = Decimal(result["annual_percent"]) / 1200
    if treatment in {"emi", "both"}:
        if months is None:
            return None
        payment = principal / Decimal(months) if rate == 0 else principal * rate / (1 - (1 + rate) ** -months)
        payment = max(1, int(payment.quantize(Decimal(1), rounding=ROUND_HALF_UP)))
        limit = months
    else:
        payment = body.contracted_emi_paise
        if payment is None:
            return None
        limit = 600
    remaining = principal
    total_interest = 0
    for month in range(1, limit + 1):
        interest = int((remaining * rate).quantize(Decimal(1), rounding=ROUND_HALF_UP))
        total_interest += interest
        due = remaining + interest
        if due <= payment or (treatment in {"emi", "both"} and month == limit):
            return {"formula": "monthly_reducing_balance_v1", "emi_paise": payment, "final_emi_paise": due,
                    "months": month, "interest_paise": total_interest, "status": "illustrative"}
        if payment <= interest:
            return {"status": "payment_does_not_cover_interest"}
        remaining = due - payment
    return {"status": "beyond_600_months"}
