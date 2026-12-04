# Financial assistant

**BR-07 · Later release · Draft for approval**

[Feature index](README.md) · [Business requirements](../BRD.md#business-requirements)

## Business outcome

Explain financial figures and projected events using the underlying calculations and records the user can access.

## Requirements

- Use the same calculation inputs and eligibility rules as the dashboard’s structured explanations. Conversational answers can expand on those explanations and link to authorized evidence.
- Explain balances, funding gaps and milestones by identifying calculation inputs, schedules, dates and assumptions.
- Show missing information when the requested result cannot be calculated with the available inputs.
- Support read-only insights about shortfalls, upcoming maturities and possible duplicate subscriptions. Preserve the distinction between an observed record and an inferred insight.
- Apply sharing rules to explanations and referenced data. Keep calculation results reproducible independently of AI.

## Acceptance criteria

- For the same snapshot and assumptions, the assistant and dashboard report the same funding gap and dates. An explanation in a family context excludes private sources and linked private values.
- For a projected debt-free date, show the schedules and assumptions that determine it. If a material balance is missing, identify the missing input.
- In a family conversation about a shortfall, explain the eligible shared commitments and declared contributions without exposing personal income, even when explicitly asked for it.

## Feature relationships

**Depends on** [BR-02 Net worth and monthly cash flow](02-dashboard.md), [BR-04 Calendar and reminders](04-calendar-reminders.md), [BR-06 Scenario simulator](06-scenario-simulator.md), [BR-08 Baseline financial digital twin](08-baseline-digital-twin.md), [BR-10 Item privacy and sharing](10-item-privacy.md).

## Open decisions

Confirm initial question types and which insights should generate alerts.
