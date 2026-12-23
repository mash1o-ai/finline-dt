# Scenario simulator

**BR-06 · Later release · Frozen planning baseline v0.6**

**Local M2 scope · 23 December 2026.** Compare a personal income interruption or recurring expense over six months alongside Forecast. Use the same dated snapshot for both runs. Clearing a comparison leaves persisted events intact. Longer horizons and family scenarios remain planned. See the [M2 user stories](../../02-plan/m2-user-stories.md).

[Feature index](README.md) · [Business requirements](../BRD.md#business-requirements)

## Business outcome

Compare a dated baseline with user-controlled changes and show how those changes affect cash, debts and goals.

## Requirements

- Prioritize income interruption and one new recurring expense as the proposed initial templates. Show first projected gap, lowest projected cash and differences from baseline. Add prepayment and retirement after required product inputs and assumptions are agreed.
- Support scenarios for income loss, a new car purchase, early repayment, falling deposit rates, passive income coverage, debt-free dates, retirement and longer-term projections.
- Show assumptions, affected inputs, horizon and differences from baseline, including first funding gap and milestone changes when calculable.
- Keep scenario overrides separate from confirmed records. Use deterministic calculations with explicit rates, rounding and dated inputs.
- Use authorized data in each view, including only eligible shared facts and declared contributions for family scenarios.

## Acceptance criteria

- With ₹12,000 opening cash and ₹7,000 baseline outflows, adding a ₹6,000 monthly expense within the forecast produces a first gap of ₹1,000 on the expense date and lowers projected cash by ₹6,000 at that point.
- A six-month salary interruption removes salary only within the scenario dates and identifies the first projected shortfall, if any. The baseline stays available.
- Two runs with the same inputs, assumptions and calculation version return the same results. When a required prepayment input is missing, show what is needed and mark the result incomplete.

## Feature relationships

**Depends on** [BR-03 Income to commitment mapping](03-income-allocation.md), [BR-08 Baseline financial digital twin](08-baseline-digital-twin.md), [BR-10 Item privacy and sharing](10-item-privacy.md).

**Supports** [BR-07 Financial assistant](07-financial-assistant.md).

## Open decisions

Confirm initial scenario templates, horizons, and accepted assumptions for growth, inflation and taxes.
