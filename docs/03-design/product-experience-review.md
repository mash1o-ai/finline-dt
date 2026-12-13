# FinLife product experience review

**13 December 2026 · 02 Plan · Proposals for approval**

Review basis is the [frozen BRD](../01-requirements-gathering/BRD.md), [approval review](../02-plan/approval-review.md) and [UI concepts](FinLife-UI-concepts.pdf). Page 6 was rendered and inspected for the three-step walkthrough below. The other flows are requirements walkthroughs. Keyboard behavior, screen reader output, privacy enforcement and usability still need verification in a working product.

## Mobile walkthrough

1. **Enter the essentials.** Starting with spendable cash and a dated bill keeps the form short. Add an explicit “I don’t know my balance” path. Keep a known zero distinct from an unknown balance and let either user record the bill.
2. **Read the first result.** The ₹2,000 gap and due date are prominent, but the “Partial forecast” badge leaves the uncertainty easy to miss. Put “Based on known amounts” next to the amount and offer one action tied to the missing information. Check that the status and action make sense when read aloud in sequence.
3. **Check the calculation.** The dated breakdown makes the arithmetic easy to follow. Add a way to correct the balance or bill from this view and return to the same forecast window. Test focus return and announcement of the updated result after a correction.

## Proposed decisions and acceptance examples

| Priority and milestone | Proposal | Observable acceptance example | Traceability |
| --- | --- | --- | --- |
| M1 · first forecast | Offer a synthetic walkthrough and a separate path to enter your own records. Label the example scope in the heading and keep sample entries out of personal reports. | Start the example, then switch to your own plan. The ₹8,000 example balance never appears in personal totals or exports. Enter a ₹10,000 bill with unknown cash and show “Add a cash balance to check coverage”. Enter ₹0 explicitly and show ₹10,000 short on known amounts. | A2/A4 · BR-01/02/08 · extends TC-08-01 |
| M1 · payment correction | Put **Record payment** and **Correct an entry** beside the explanation when the user has edit access. Preview which bill and amount will change. | Record ₹3,000 against a ₹5,000 bill, then correct it to ₹2,000. The remaining amount changes from ₹2,000 to ₹3,000. Calendar and forecast agree and the correction history remains visible. | A2 · BR-02/04/08 · extends TC-04-02 |
| M1 · family sharing | Show independent **Private**, **Shared for viewing**, and **Set aside for a bill** states where applicable. Keep the contribution form separate from the account-sharing control. Explain the effect of stopping a share before confirming. | Share an account for viewing and check that the shared net worth changes while the bill forecast stays the same. Then switch to Family from a second session after access is revoked. Current data loads without the old amount appearing in the chart, table or export preview. | A3 · BR-02/09/10/12 · extends TC-02-04/08 and TC-12-02 |
| M1 · report comprehension | Give the chart, data table and explanation the same date range and scope. Let users filter the details while preserving the headline’s reporting period. Evaluate the on-screen report before estimating file formats. | Show recorded October and December balances with November missing. Display the difference since October with its exact endpoints. Suppress a month-over-month claim and make November “No record” in the table. | A4 · BR-02/12 · extends TC-02-06 |
| M2 · scenario usability | Put the selected horizon and earliest affected event near the assumptions. Show separately when a change starts outside the displayed window. | Schedule a new cost on day 45. The 30-day view says when it starts and offers the 90-day view. The longer view shows the cost once and the saved plan remains intact. | A6 · BR-06/08 · extends TC-06-02 |
| M2 · support handoff | Offer **Report a calculation issue** from the explanation. Preview the category and optional diagnostic reference before submission. | Open Help and Support from a family forecast. The draft contains the selected category. No family name, amount or document is attached automatically. The requester sees the ticket in My Tickets after submitting. | A6 · BR-10/16 · extends TC-16-01/03 |

Review the first forecast and payment correction together before expanding the UI. Use two synthetic accounts for the family walkthrough and include a keyboard-only pass through the balance form, explanation and chart table. Ask users to explain the next bill, the gap and the missing input in their own words. Keep report formats, scenario polish and support entry points separately estimable. Record approved changes and new case IDs in the tracker after review.
