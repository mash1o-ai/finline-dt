# Baseline financial digital twin

**BR-08 · First release · Frozen planning baseline v0.6**

[Feature index](README.md) · [Business requirements](../BRD.md#business-requirements)

## Business outcome

Project expected income, obligations, liquid cash and dated events from a person's recorded financial position.

## Requirements

- Apply [loan reset rules](../calculation-rules.md#loan-rate-resets) to eligible loans. Reforecast interest, instalments, remaining tenure and funding gaps from the applicable reset or repayment date. Explain the old and new rates, rule version, source and schedule status. Preserve posted payment history.

- Select calculation rules by product, jurisdiction and effective date. Support opening-date rules and periodic rules that change during the forecast. Keep source details, version and formula identifier available for audit and replay. Change rates through catalog entries and use a new formula identifier for changed arithmetic.
- Reject overlaps and flag gaps for applicable rule periods. Before enabling a government scheme rule, verify its official source, publication and effective dates, eligibility, transitions and any rounding or withholding provisions. See [calculation rules](../calculation-rules.md).

- Quick start requires a dated opening cash balance and one upcoming commitment. Accept the next inflow when known. Show a partial result and the missing input that could change it. Offer a next-30-days view over the proposed 90-day baseline.
- Use a dated starting position and scheduled events to build the proposed 90-day forecast. Show opening cash, dated changes, available cash and the first projected shortfall.
- Use decimal currency arithmetic and explicit rounding. Label estimated events and missing inputs and show the date of balance observations.
- Treat FD principal released at maturity as a movement into available cash. Count interest as income. Count scheduled payments and allocations once in the relevant view.
- Recalculate following confirmed edits to eligible records, event statuses or funding assignments.

## Acceptance criteria

- For an illustrative floating loan at an 8% benchmark plus a 1% spread, a benchmark change to 9% effective 1 January keeps the loan at 9% through 31 January when its next eligible reset is 1 February. Apply 10% from the reset. A comparable loan still in its fixed-rate period remains at 9%.
- A verified lender schedule that replaces a ₹22,000 EMI with ₹23,500 starting 5 February leaves the January payment intact, creates one ₹23,500 February commitment, and refreshes forecast gaps and reminders. If the reset date or repayment treatment is unknown, flag the forecast and keep the last confirmed schedule visible.

- For an illustrative ₹1,00,000 principal over two accrual days with 5% on the first day and 7% on the second, actual-days-over-365 simple interest is ₹32.88. A term locked at opening keeps the earlier rate after the change. Both results identify the rules applied.
- If a required date has no applicable rule, return an explicit missing-rule result. Reject overlapping catalog entries before running a forecast.

- A one-off ₹6,000 reimbursement increases projected cash once on its expected date. When ₹4,000 is received and reflected in the opening balance, the forecast includes only the outstanding ₹2,000 on its revised date and labels it expected.

- With ₹8,000 opening cash and a ₹10,000 bill, show a ₹2,000 gap on known inputs and flag unknown inflows. If a confirmed prior ₹3,000 payment is reflected in the opening balance, do not deduct it again. A linked card settlement reduces cash and the outstanding card balance without repeating the original expense.
- An FD releases ₹1,00,000 principal and ₹5,000 interest at maturity. Available cash increases by ₹1,05,000 and income increases by ₹5,000.
- Given ₹20,000 opening cash on 1 December, a ₹30,000 payment on 5 December and ₹15,000 income on 6 December, the first projected gap is ₹10,000 on 5 December.

## Feature relationships

**Depends on** [BR-01 Financial inventory](01-financial-inventory.md), [BR-03 Income to commitment mapping](03-income-allocation.md), [BR-04 Calendar and reminders](04-calendar-reminders.md), [BR-10 Item privacy and sharing](10-item-privacy.md).

**Supports** [BR-02 Individual and Family Dashboards](02-dashboard.md), [BR-06 Scenario simulator](06-scenario-simulator.md), [BR-07 Financial assistant](07-financial-assistant.md), [BR-09 Family group and shared planning](09-family-planning.md).

## Open decisions

Validate a prompt for the missing input most likely to change a partial result, such as the date of the next EMI.

Confirm the 90-day horizon and treatment of uncertain dates, missing liquid balances, and events on the same day.
