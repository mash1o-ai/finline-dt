# Individual and Family Dashboards

**BR-02 · First release · Frozen planning baseline v0.6**

[Feature index](README.md) · [Business requirements](../BRD.md#business-requirements)

## Business outcome

Help users understand their own financial position and help family members plan together using the records they choose to share.

## Requirements

- Lead with the next projected funding gap, available cash and upcoming commitments. Show net worth separately and distinguish recorded activity from projected figures. Provide a structured “Why this amount?” explanation with eligible inputs, dates, assumptions and exclusions.
- Show dated net worth as assets less liabilities and provide drill-down to included records and balance dates.
- Show monthly income, outflows, surplus and passive income. Count passive income within total income once. Show EMI, recurring living costs, subscriptions and investment contributions as applicable.
- Provide a separately labeled Individual Dashboard and Family Dashboard. Let accepted family members switch between them. People without an accepted membership can use the Individual Dashboard.
- Show when inputs are estimated, stale or missing. Distinguish account balances from cash flow, and treat transfers and returned principal separately from earnings.

### Individual Dashboard

- Show the person's available cash, upcoming commitments, next projected funding gap, 30-day view of the baseline forecast, monthly cash flow and net worth. Include their private and shared personal records in their own view.

### Individual Investments and Liabilities views

When [automatic pricing](15-market-pricing.md) is enabled, show the refreshed valuation, source and timestamp. Keep stale or manual values available offline.

- Provide an Investments view for every holding and savings instrument recorded in the inventory, including custom entries. Show dated value, recorded contributions and payouts, allocation by category, and upcoming distributions and maturities. Show cost basis or return when the required inputs are present. Label stale or missing values and explain what the totals cover.
- Provide a Liabilities view for every recorded debt and amount owed, including custom entries. Show outstanding balance, EMI or minimum due, payment dates, rate type, upcoming resets, and maturity or expected closure where known. Distinguish confirmed lender schedules from estimates, and drawn balances from available credit limits.
- In both views, allow filtering by type and selecting an item for its recorded history, current snapshot and eligible forecast. Use date labels and avoid projecting a value where the inputs or applicable rules are missing. The later-release [News Dashboard](07-financial-assistant.md#personal-news-dashboard) can be opened from either view.

### Family Dashboard

- Show shared net worth, upcoming shared bills, assigned payers, goal progress, and household funding gaps. Distinguish contributions already received from amounts pledged by the due date.
- Use only authorized shared records and declarations. Count joint records once and label the coverage of family figures. Include visibility-only balances in shared net worth when eligible. Use only explicitly designated funds or declared contributions for bill coverage.
- Apply the same visibility rules to summaries, forecasts and drill-downs. After revocation, recalculate affected family figures and preserve the owner's Individual Dashboard.

### Charts on both dashboards

| Time period | Individual Dashboard | Family Dashboard |
| --- | --- | --- |
| Historical | Net worth trend from dated balances and monthly bars for recorded income and outflows. | Shared net worth trend and recorded shared contributions and payments. |
| Current | Assets versus liabilities, available cash as of the latest eligible balance date, and current-month income versus outflows. | Shared assets versus liabilities and received versus pledged contributions for upcoming shared bills. |
| Forecast | Projected daily available cash, with the first funding gap marked. Offer 30- and 90-day views. | Projected shared funding over time, with bill due dates and the first expected shortfall marked. Offer 30- and 90-day views. |

- Label each chart with its period and INR units. Separate recorded and projected values with labels and line styles. Provide a keyboard-accessible way to inspect dates and amounts, plus a readable data table or text summary.
- Build history from dated balances and recorded events. Flag missing periods and show an empty state for a new user with no history. Reconcile each chart with the supporting dashboard totals for the same scope and date. Label partial forecasts and identify missing inputs.
- Enforce family access on plotted values, tooltips, linked details and supporting data tables. When sharing is revoked, refresh affected historical, current and forecast series using currently authorized inputs.

## Acceptance criteria

- The Investments view includes a dated mutual fund holding and a manually recorded custom bond. A linked SIP appears as a contribution without creating another holding. The bond's missing valuation is flagged and excluded from the known-value total.
- The Liabilities view shows a ₹50,000 credit-card balance with a ₹2,500 minimum due and a floating-rate loan with its next reset date. The card's unused limit is shown separately. A modelled EMI change is labelled as estimated.

- With October net worth of ₹2,00,000, no November balance and a 4 December balance of ₹2,40,000, plot October and December at their recorded values and mark November missing. If no dated history exists, show an empty state while still displaying available current data.
- With ₹20,000 starting cash, a ₹30,000 payment due 5 December and ₹15,000 income due 6 December, show a ₹10,000 shortfall on 5 December. Label the forecast series as projected and report the same shortfall in the chart and its supporting summary.
- After a member stops sharing an account, family chart totals, tooltips and supporting tables omit it across all three time periods. Its eligible data remains in the owner's individual charts.

- A property worth ₹10,00,000 with ₹5,000 available cash and a ₹10,000 bill due before any new inflow produces a ₹5,000 funding gap. The explanation shows which amount is spendable and links to the bill.
- Given ₹38,50,000 in assets and ₹13,65,000 in liabilities, net worth is ₹24,85,000.
- Given ₹95,000 total income including ₹15,000 passive income, and ₹62,400 outflows, show a ₹32,600 surplus. The passive income breakdown does not increase total income.
- The Individual Dashboard shows a member's ₹50,000 shared account and ₹20,000 private deposit. The Family Dashboard shows only the ₹50,000 shared account in net worth. If it was shared for visibility only, no amount from it is available for shared bills.
- For a ₹45,000 shared bill with ₹20,000 received and ₹15,000 pledged before its due date, show a ₹25,000 gap based on received funds and a ₹10,000 projected gap without exposing a funding source.
- A pending invite grants no family access. After acceptance, the member can switch dashboards. If another member revokes sharing, the affected item disappears from family totals and drill-downs and remains visible to its owner.

## Feature relationships

**Depends on** [BR-01 Financial inventory](01-financial-inventory.md), [BR-08 Baseline financial digital twin](08-baseline-digital-twin.md), [BR-09 Family group and shared planning](09-family-planning.md), [BR-10 Item privacy and sharing](10-item-privacy.md), [BR-11 Joint records and change history](11-joint-records.md).

**Supports** [BR-07 Financial assistant](07-financial-assistant.md).

## Open decisions

Validate a payday view showing what is due before the next inflow, the amount already covered and the amount still needed.

Confirm stale-balance thresholds and default month display.
