# M1 individual dashboard

Open **Dashboard** after signing in. Use **Overview**, **Investments**, or **Liabilities**. Add instruments, dated balances, settlement activity and optional instrument terms in **My money**.

## Overview

The dashboard reads current balances, recorded cash flow and the baseline forecast in one owner-scoped database transaction. Net worth uses the latest eligible observation for each active instrument, with missing and stale values identified in the balance list. The current month uses UTC settlement dates. Earned income and passive income count once. Transfers and returned principal are separate from earnings, and an unknown payout split is identified next to the cash-flow figures.

Historical net worth uses the last observation of each active instrument within each month. A month with no known observation remains blank. A month with only some balances is labeled partial, and the chart table identifies the values plotted. Use the data tables to inspect charts by keyboard.

The 30- and 90-day cash projections use the same engine as **Forecast**. The first shortfall identifies its date and amount. Its explanation shows opening cash observations, subsequent recorded changes, and projected cash movements through the gap. Property and other non-cash assets are outside available cash.

## Instrument views

- **Investments** includes manual and custom holdings, contributions and payouts, dated values, known allocation by type, and an optional cost basis and unrealized gain or loss. Enter planned cash events to see projections.
- **Liabilities** includes manually tracked credit limits, minimum dues, rate types, reset dates and maturity or closure dates where known. Unused credit is separate from the outstanding balance. Lender schedules retain their recorded certainty, and modeled EMIs are labeled estimated.
- Both views use a 90-day provisional threshold for stale manual balances. Detail shows up to 12 months of recorded history and activity, plus upcoming activity in the selected forecast window.

`GET /api/v1/dashboard?horizon_days=30` returns this report. It also accepts 90. SQLite migration `0006` adds nullable terms to existing inventory instruments. The [acceptance tests](../../tests/test_dashboard_acceptance.py) cover six BR-02 stories, including isolation from a second account. The [browser flow](../../frontend/tests/forecast.spec.ts) checks the dashboard gap explanation and the chart table with external requests blocked.
