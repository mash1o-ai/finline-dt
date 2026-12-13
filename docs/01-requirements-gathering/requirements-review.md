# FinLife requirements review

**Reviewed:** 13 December 2026. **Decision:** Baseline frozen for planning. Implementation and release approval remain pending.

The [BRD](BRD.md), [feature index](features/README.md) and [completion tracker](../02-plan/completion-tracker.csv) describe a zero-fee offline POC with manual financial records, two dashboards, a cash forecast and opt-in family sharing. Later capabilities include verified imports, simulations, document Q&A, configurable AI, news and market quotes.

## Findings and decisions before approval

| Priority | Finding | Decision or evidence needed |
| --- | --- | --- |
| High | The proposed M1 includes broad instrument coverage, several dashboards and family permissions. Work has yet to start and December milestones are at risk. | Estimate the two end-to-end acceptance flows below, decide the minimum M1 scope and replan milestone dates with confirmed capacity. Track any explicitly deferred work by BR ID. |
| High | Forecast correctness depends on rules for missing balances, same-day deposits, overdue events and double counting across records. The specs identify these cases, but some decision defaults remain open. | Approve the source of truth for each event, the eligibility and ordering rules, and fixture outcomes for transfers, partial payments, and revised loan schedules. Start with verified lender schedules where product-specific rules are unavailable. |
| High | Family permissions affect derived values as well as individual records. Departure, joint editing, and sole-admin succession affect who keeps access. Offline accounts also need a recovery and backup plan. | Approve membership and ownership transitions, then verify revocation across the dashboards, charts, forecasts, exports and later retrieval. Agree setup recovery and retention policies before using real records. |
| High | A reference to an official rule or market provider does not establish that it is available, current or applicable. | Require evidence for government and lender rules and provider access. Keep offline demonstrations on synthetic fixtures. Validate dated quotes and currency coverage before enabling live valuation. |
| Medium | AI and document features need an evidence and permission test in addition to answer quality. | Verify source citations, missing-evidence behavior, no unconfirmed record changes, and current access on each retrieval. Test the no-consent path and configured model outage. |
| Medium | Individual chart accessibility and offline usability are specified in individual requirements. Measurable POC usability and performance targets remain open. | During planning, agree a sample inventory size, forecast response target and completion criteria for a keyboard-accessible, narrow-screen workflow. |

## End-to-end acceptance flows

1. **Individual:** On a fresh offline setup, sign in, record opening cash and a dated bill, and verify when a late receipt leaves a shortfall. Record a partial payment reflected in cash, then reconcile it so the forecast shows the remaining amount once. Compare calendar, dashboard and 30-day chart values with the same dated inputs.
2. **Family:** Invite a second local account. Verify it has no access before acceptance. Share one item and pledge a contribution backed by a private source. Confirm the pledge affects shared funding exactly once. Revoke sharing and check that charts, drill-downs and new exports exclude the revoked item while its owner retains access.

Requirements checks cover document and tracker consistency. Product behavior, performance and the delivery date require implementation evidence.
