# Scenario simulator

**BR-06 · Later release · Draft for approval**

[Feature index](README.md) · [Business requirements](../BRD.md#business-requirements)

## Business outcome

Compare a dated baseline with user-controlled changes and show how those changes affect cash, debts and goals.

## Requirements

- Support scenarios for income loss, a new car purchase, early repayment, falling deposit rates, passive income coverage, debt-free dates, retirement and longer-term projections.
- Show assumptions, affected inputs, horizon and differences from baseline, including first funding gap and milestone changes when calculable.
- Keep scenario overrides separate from confirmed records. Use deterministic calculations with explicit rates, rounding and dated inputs.
- Use authorized data in each view, including only eligible shared facts and declared contributions for family scenarios.

## Acceptance criteria

- A six-month salary interruption removes salary only within the scenario dates and identifies the first projected shortfall, if any. The baseline stays available.
- Two runs with the same inputs, assumptions and calculation version return the same results. When a required prepayment input is missing, show what is needed and mark the result incomplete.

## Feature relationships

**Depends on** [BR-03 Income to commitment mapping](03-income-allocation.md), [BR-08 Baseline financial digital twin](08-baseline-digital-twin.md), [BR-10 Item privacy and sharing](10-item-privacy.md).

**Supports** [BR-07 Financial assistant](07-financial-assistant.md).

## Open decisions

Confirm initial scenario templates, horizons, and accepted assumptions for growth, inflation and taxes.
