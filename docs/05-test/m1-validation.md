# M1 validation through slice 7

The [M0 sign-off](../06-deliver/m0-signoff.md) covers the accepted foundation. This report adds evidence for the seven M1 slices on `phase-1-personal-family-planning`. The [completion tracker](../02-plan/completion-tracker.csv) holds the 41 completed stories and their registered acceptance selectors. The [implementation plan](../04-develop/m1-implementation-plan.md) tracks later slices.

| Implemented area | Behavior covered | Evidence |
| --- | --- | --- |
| M0 foundation | Local setup and sign-in, isolated records, diagnostics, migrations and frontend/backend startup | [M0 sign-off](../06-deliver/m0-signoff.md), [browser walkthrough](m0-setup-walkthrough.md) |
| 1. Accounts and family membership | Private accounts, seven-day invitations, revoke and resend, member access, admin transfer and departure | US-12-01, US-12-05 and US-09-02 in the tracker and [browser flow](../../frontend/tests/families.spec.ts) |
| 2. Financial inventory and sharing | Item lifecycle, dated valuations and cash events, linked items, payout splits, single-bill funding preview, explicit grants and revocation | US-01-01–07 and US-10-01 in the tracker and [browser flow](../../frontend/tests/inventory.spec.ts) |
| 3. Calendar, reminders and income allocation | Recurring occurrences, dated partial settlements, reminders and per-date dismissal, priority allocation of confirmed income | US-03-01–03 and US-04-01–02 in the tracker and [browser flow](../../frontend/tests/calendar.spec.ts) |
| 4. Baseline financial forecast | Cash projection and partial inputs, dated opening reconciliation, 30/90-day consistency, payout splits, rule changes and loan revisions | US-08-01–08 in the tracker, [acceptance cases](../../tests/test_forecast_acceptance.py), and [browser flow](../../frontend/tests/forecast.spec.ts) |
| 5. Individual dashboard | Current net worth, recorded monthly cash, dated history, projected gap, investments and liabilities | US-02-01/02/06/07/09/10 in the tracker and [acceptance cases](../../tests/test_dashboard_acceptance.py) |
| 6. Joint records and family planning | Canonical balances, ownership and payer separation, audited shared edits, private pledges, received and projected gaps, departure | US-11-01/02, US-03-04 and US-09-01 in the tracker, [acceptance cases](../../tests/test_family_planning_acceptance.py), and [browser flow](../../frontend/tests/family-planning.spec.ts) |
| 7. Family Dashboard and account controls | Scope switching, history consent, current balances and projected gaps, revocation, regenerated exports and offline workflow | [Acceptance cases](../../tests/test_family_dashboard_acceptance.py) and [browser flow](../../frontend/tests/inventory.spec.ts). Approved local deletion and restore are covered by the [retention acceptance test](../../tests/test_local_retention_acceptance.py). Hosted execution remains blocked under US-12-03. |

## Data correctness and privacy regressions

The [additional backend tests](../../backend/tests/test_m1_hardening.py) run in the full backend pytest suite in CI. They supplement the registered acceptance tests.

| Scenario | Expected result |
| --- | --- |
| Read calendar history before and after recorded cancellation | Settlements contribute only through the requested date. Cancellation affects status and remaining amount from its UTC date onward. |
| Submit two competing payments and retry the accepted request | One payment is recorded when both cannot fit the outstanding balance. An identical retry returns the existing result. |
| Cross a short month, leap-year boundary or weekly window edge | The calendar preserves the original recurrence anchor and includes dates within the requested window. |
| Allocate more than one dated receipt to multiple bills | Priority and due dates determine eligible funding. No receipt is counted twice and later cash cannot fund an earlier bill. |
| Archive and restore a previously disclosed item | Restore does not reinstate the revoked family disclosure. |
| List 1,000 occurrences or reminders with unrelated and future-settlement data present | Owner and date filters apply, partial balances remain correct and each request uses at most three SELECTs, including session lookup. |

An as-of date filters settlement inclusion and cancellation status. Expected dates and amounts use current event revisions. A historical view with all prior field values would require versioned event data.

## Calendar read performance

A synthetic SQLite fixture with 1,000 matching events and their settlements reproduced a per-event settlement query on both read endpoints. Event selection and dated settlements now load in a read transaction with a bounded query count.

| Endpoint | SELECTs before and after | Median observed before and after |
| --- | --- | --- |
| Occurrences | 1,002 → 3 | 69.5 → 46.2 ms |
| Reminders | 1,002 → 3 | 46.2 → 19.8 ms |

Each timing is the median of five in-process API requests. CI enforces the query count and response correctness. Timings describe this fixture. Response size and memory use still grow with the result set.

For future larger datasets, benchmark mixed reads and writes, aged reminder history and schedules with long gaps. Measure response size, memory and latency distributions against production-like workloads before choosing a pagination strategy. Add historical field revisions only if users need to reproduce earlier forecasts after an event is edited.

## Forecast-specific regression checks

The [BR-08 suite](../../tests/test_forecast_acceptance.py) checks missing cash and inflow dates, settlement replay, maturity principal and income, partial reimbursements, overlapping windows, rule conflicts and missing periods, fixed and floating loan resets, and verified schedule changes. Additional cases cover private rule and forecast data, an idempotent tenure change, and a reducing-balance repayment example. The [migration suite](../../backend/tests/test_migrations.py) verifies that an upgrade from `0004` preserves existing scheduled records.

## Repeat the checks

From the repository root, run the registered gate and the full backend suite. Use the [development test commands](../04-develop/README.md#test-locations-and-commands) for the frontend and Chromium checks.

```sh
backend/.venv/bin/python scripts/validate_features.py
(cd backend && uv run --offline --no-sync python -m pytest -q)
(cd backend && uv run --offline --no-sync python -m pytest -q -s tests/test_m1_hardening.py)
```
