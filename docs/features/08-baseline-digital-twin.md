# Baseline financial digital twin

**BR-08 · First release · Draft for approval**

[Feature index](README.md) · [Business requirements](../BRD.md#business-requirements)

## Business outcome

Project expected income, obligations, liquid cash and dated events from a person's recorded financial position.

## Requirements

- Use a dated starting position and scheduled events to build the proposed 90-day forecast. Show opening cash, dated changes, available cash and the first projected shortfall.
- Use decimal currency arithmetic and explicit rounding. Label estimated events and missing inputs and show the date of balance observations.
- Treat FD principal released at maturity as a movement into available cash. Count interest as income. Count scheduled payments and allocations once in the relevant view.
- Recalculate following confirmed edits to eligible records, event statuses or funding assignments.

## Acceptance criteria

- An FD releases ₹1,00,000 principal and ₹5,000 interest at maturity. Available cash increases by ₹1,05,000 and income increases by ₹5,000.
- Given ₹20,000 opening cash on 1 December, a ₹30,000 payment on 5 December and ₹15,000 income on 6 December, the first projected gap is ₹10,000 on 5 December.

## Feature relationships

**Depends on** [BR-01 Financial inventory](01-financial-inventory.md), [BR-03 Income to commitment mapping](03-income-allocation.md), [BR-04 Calendar and reminders](04-calendar-reminders.md), [BR-10 Item privacy and sharing](10-item-privacy.md).

**Supports** [BR-06 Scenario simulator](06-scenario-simulator.md), [BR-07 Financial assistant](07-financial-assistant.md), [BR-09 Family group and shared planning](09-family-planning.md).

## Open decisions

Confirm the 90-day horizon and treatment of uncertain dates, missing liquid balances, and events on the same day.
