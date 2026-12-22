# M1 baseline financial forecasting

This implementation covers [BR-08](../01-requirements-gathering/features/08-baseline-digital-twin.md) and tracker cases TC-08-01 through TC-08-08. The forecast is available to the signed-in account from **Forecast**. Use **My money** to enter account balances and scheduled cash activity.

## Cash-flow baseline

- Enter one or more dated balances on liquid account instruments. An observation is a closing balance for its UTC date. Posted settlements through that date are already reflected in it. Later settlements contribute once to starting cash.
- For posted activity on another instrument, link it to the cash account used for settlement. Unlinked activity can be replayed when all cash accounts have known balances on a common date. Otherwise the projection lists the unreconciled inputs. Account instruments are treated as spendable cash in this slice.
- The 30- and 90-day windows both include today and their ending date. They use identical date and ordering rules. The forecast projects unpaid outflows due today or later and carries overdue unpaid outflows into today. Overdue expected inflows require a new date. The engine nets cash movements by day to measure end-of-day shortfalls.
- Settlement entries are recorded cash. Upcoming cash entries retain their certainty and show the unpaid remainder. Income assignments and reminder dismissals do not move cash. For a maturity or payout, enter the gross proceeds and optionally the expected interest or income. The remaining expected proceeds increase liquid cash. The interest component counts as income, and the balance as returned principal. When the split is missing or inconsistent, the breakdown stays unknown.
- The forecast reports the first shortfall from known inputs. It reports unknown cash and no quantified shortfall if all opening balances are missing. Other gaps can change when users supply missing amounts, due dates, or receipts.

An as-of request uses current expected event fields with date-cutoff observations and settlements. Use the lender revision history for the previous values of schedule records. Projections do not store a complete historical snapshot of edited inventory. Users should record one cash settlement for a card payment and avoid duplicating it as a cash expense. Transfers need both dated cash legs when both accounts are in scope.

## Effective-dated rules

The private catalog is scoped by account, product or benchmark, and jurisdiction. Each version supplies an inclusive start date, an optional exclusive end date, a source URL, a review date, and a formula identifier. Saving a new version can explicitly close the preceding open version at its new start. Overlapping intervals and duplicate versions are rejected. Rules are entered locally. Source URLs are saved without being fetched.

The interest preview uses simple interest, actual days over 365, and half-up rounding once to integer paise. It selects a fixed rate at opening or splits periodic accrual at effective boundaries. It returns each contributing version and an explicit missing date if a gap prevents a total. The repository ships without government scheme rates.

## Loans and financed purchases

Use **Loans** or **Entry → Loan / EMI purchase** for a home loan or financed purchase. Enter only the outstanding principal, the annual rate from the lender, its effective date, remaining monthly term, first affected due date and source. Enter any down payment separately as a debit. A no-interest purchase uses a rate of zero. Use **Entry → Shopping** for a purchase paid in full.

1. Preview monthly reducing-balance payments and the final rounding adjustment. Compare dates, interest and payments with the lender before confirming. The schedule assumes full monthly periods and excludes fees and daily proration.
2. Saving creates a private liability, dated valuation, schedule and audit entry together. Payments become due events. Record payments against these events to avoid counting the same expense twice.
3. For a rate change, select the existing loan. Enter the lender’s outstanding balance at the change, revised annual rate and term. A floating loan uses the supplied rate until another reset is recorded. No lender feed is connected.
4. The effective date controls the current rate and balance displayed on Home. Future payments already reflect a confirmed future reset. The loan table and graphs show rate and instalment history. Calendar, Forecast and Reports distinguish scheduled debt from settled spending.

The first affected EMI must match the earliest scheduled payment in the revision window. The batch rejects overlapping open recurring debt commitments, settled or partially paid instalments in that window, and changes preceding a later revision. Use the individual lender adjustment for irregular dates. Principal snapshots are updated from recorded balances, never inferred from the whole EMI amount.

## Loan terms and lender revisions

The rate preview evaluates fixed, floating and hybrid terms. It applies a benchmark only at the supplied contractual reset date, adjusts it by the spread and applies the floor and cap. Give the calculator each contractual reset as its own evaluation. The optional monthly reducing-balance preview uses the supplied outstanding balance and repayment treatment to illustrate an EMI, remaining term and interest. This model uses nominal monthly rates and paise rounding. A lender may use different day counts, compounding, fees or a different schedule.

A verified lender revision can update, add or cancel prospective instalments. The API supports an atomic batch. The Loans screen previews a complete monthly schedule. Forecast also supports a single lender adjustment. Additions require an idempotency key. Payable occurrences retain stable IDs when amounts or dates change. Prior amounts and dates, the user-entered source reference, and the applied changes are recorded in the revision history. Already paid or partially paid instalments remain in the ledger. Missing reset dates, effective dates or repayment treatment leave the notice pending and retain current confirmed amounts. When a model is supplied with the notice, its result is stored separately from the lender's figures.

## API and verification

| Route | Behavior |
| --- | --- |
| `GET /api/v1/forecast?horizon_days=30` | Personal INR projection. Accepts 30 or 90 and an optional `as_of` date. |
| `GET/POST /api/v1/calculation-rules` | List and add private catalog entries. `close_previous=true` explicitly ends the prior open version. |
| `POST /api/v1/calculation-rules/accrual` | Preview interest and version provenance. |
| `POST /api/v1/loan-plans` | Requires an idempotency key. Omit approved for preview. Submit the reviewed schedule as approved to persist a matching calculation atomically. |
| `POST /api/v1/loan-rates/preview` | Preview reset rate and optional modeled repayment. |
| `GET/POST /api/v1/instruments/{id}/loan-revisions` | Read or apply owner-scoped lender revisions. |

Migration `0005` adds the catalog, lender history and expected payout split. The [registered verification](../../tests/test_forecast_acceptance.py) covers the eight frozen stories and has additional privacy, retry and repayment cases. The [browser test](../../frontend/tests/forecast.spec.ts) checks the projection and the horizon switch offline. Family forecasts and dashboard charts belong to later M1 slices.
