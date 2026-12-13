# Calendar and reminders

**BR-04 · First release · Frozen planning baseline v0.6**

[Feature index](README.md) · [Business requirements](../BRD.md#business-requirements)

## Business outcome

Help people prepare for payments, income, renewals, and maturity events before they occur.

## Requirements

- Track scheduled, partially paid, paid, overdue and cancelled occurrences. Track closure on the recurring commitment and preserve prior occurrences. Capture actual amount and date paid. Dismissing a reminder leaves the obligation intact. Carry the unpaid balance forward as overdue until it is paid, cancelled or rescheduled.
- Display dated one-off and recurring events with amount if known, status, and linked financial record.
- Cover income, card and EMI due dates, SIPs, subscriptions, insurance premiums, annual fees, maturity and loan closure.
- Show upcoming loan resets. When a verified revised schedule supersedes future instalments, reflect the new amounts and dates in reminders without duplicating obligations. Label modelled changes as estimates.
- Support in-app reminders, and let users mark commitment occurrences paid or skipped and close an ongoing commitment.
- Stop future scheduled occurrences after closure, preserve past status, and reflect schedule changes in reminders and forecasts.

## Acceptance criteria

- After ₹3,000 is paid on a ₹5,000 bill, show ₹2,000 remaining. Dismissing the reminder does not change the amount. If the due date passes, flag ₹2,000 overdue and include it once in the forecast. For a recurrence on the 31st, test the proposed last-day-of-month fallback and return to the 31st where available.
- When a loan closes in June, the July EMI disappears from upcoming commitments and reminders. Completed EMI history remains accessible.
- On FD maturity, the calendar distinguishes released principal from interest. A family reminder excludes any event derived from an unshared record.

## Feature relationships

**Depends on** [BR-01 Financial inventory](01-financial-inventory.md), [BR-10 Item privacy and sharing](10-item-privacy.md).

**Supports** [BR-03 Income to commitment mapping](03-income-allocation.md), [BR-07 Financial assistant](07-financial-assistant.md), [BR-08 Baseline financial digital twin](08-baseline-digital-twin.md), [BR-09 Family group and shared planning](09-family-planning.md).

## Open decisions

Validate a 30-day renewal review with the total and largest upcoming charge. Explore duplicate detection once verified imports provide enough evidence.

Confirm reminder lead times, handling of dates in short months, and whether email is needed for launch.
