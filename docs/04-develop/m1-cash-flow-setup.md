# Focused instrument setup for cash-flow planning

Open **My money**, select an item, and use its suggested action. Existing ledger entries and the generic cash activity form are still available.

| Instrument | Suggested action and forecast effect |
| --- | --- |
| Cash or bank account | Enter a dated spendable balance. Add a next deposit and classify its source. Balances older than 90 days are flagged for review. |
| Bill, subscription or insurance policy | Schedule the next payment or premium renewal and optionally repeat it. The existing calendar, reminders and settlement records track what remains due. |
| Loan | Schedule the next EMI using the confirmed lender amount when available. The item shows the next contractual reset if recorded. Apply lender revisions through the existing Forecast controls. |
| Credit card | Choose the statement amount, the recorded minimum if known, or another explicit planned payment. The minimum and outstanding balance are displayed separately. Only the chosen payment amount becomes an obligation. |
| FD or RD | Enter the maturity date and gross proceeds. Enter expected interest when known. The cash projection shows the gross proceeds and keeps unknown income splits unknown. |
| Chit fund | Schedule the gross instalment and any confirmed credit. Enter the payout separately. A payout leaves remaining instalments scheduled. |
| Mutual fund or SIP | Schedule a contribution against the holding. Other holdings and custom items can use manual dated valuations and generic cash activity. |

Use the existing event links shown in the setup panel when a payment amount or date changes. The guided create requests guard against another same-kind event for the same item and date. Both existing creation routes now accept an optional `Idempotency-Key` for safe retries. Existing callers and multi-event records can continue through the generic form.

The personal forecast preserves the main expected projection and shows a separate first shortfall when estimated receipts are excluded and the result differs. A confirmed, dated payout with known amount contributes to spendable cash. For income assignments, only evidenced interest or income contributes, after accounting for any receipts already recorded. Returned principal stays separate. Family reports retain their existing sharing rules.

Verification covers idempotent creation, edit-in-place, partial settlement, stale opening balances, overlapping forecast windows, maturity splits, chit coverage and privacy. The [offline browser test](../../frontend/tests/guided-cash.spec.ts) selects a card statement payment and changes its due date using the same occurrence. The [API regressions](../../backend/tests/test_m1_hardening.py) exercise the forecast and allocation paths. Market pricing remains scheduled under BR-15.
