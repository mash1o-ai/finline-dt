# FinLife UI design proposal

**13 December 2026 · For discussion in 02 Plan · Decision A4 pending**

[View the six screen concepts (PDF)](FinLife-UI-concepts.pdf) · [Review the approval decisions](../02-plan/approval-review.md) · [Dashboard requirements](../01-requirements-gathering/features/02-dashboard.md) · [Frontend design](foundation-lld.md#frontend-design)

Design for someone checking their phone before a bill falls due. Start with one answer, its date and one useful action. A user who wants more detail can follow the figure to its calculation, calendar event and underlying record. Use plain language on screen. Keep “digital twin” as the product concept.

The PDF contains independent, synthetic examples. The controls illustrate the intended interactions. The financial examples are unrelated households or scenarios. No application behavior, research result or new release commitment is implied.

## Suggested experience

| PDF page | User question | Behavior to review | Existing test reference |
| --- | --- | --- | --- |
| 1 · Individual | Will rent be covered? | Put the first projected gap above the month-end figure. **Why this amount?** shows cash, bill and late receipt in date order. **Review bill** opens its calendar entry. | TC-02-02, TC-02-07, TC-08-03 |
| 2 · Family | How much do we still need? | Show received funds, promises and the remaining gap. Preview exactly what the family will see before confirming a contribution. A draft has no effect on shared totals. | TC-02-04, TC-03-04, TC-09-01, TC-10-01 |
| 3 · History | Why did my net worth change? | Show the current balance beside the history. Compare dated observations. A missing month breaks the line. Offer to add the missing balance. | TC-02-06, TC-02-08 |
| 4 · Report | What changed last month? | Select scope, period and comparison. Show a one-page preview, with the most important change in words and the amounts beneath. The builder and formats need additional approval. | TC-02-01, TC-12-02 cover inputs and access only |
| 5 · What if? | Can I take on another monthly cost? | Compare a scenario with the unchanged current plan. Label the first gap, minimum cash, difference and assumptions. Let users clear the change in one step. | M2 · TC-06-01, TC-06-02 |
| 6 · Mobile | Can I start without a full inventory? | Ask for dated spendable cash and a bill. Let the next receipt stay unknown. Show what could change the partial answer and offer to add that one fact. | TC-08-01, TC-02-02 |

### Navigation and privacy

- **Home** shows the next gap, today's cash, due items, a 30/90-day chart and a separate net worth summary. If the known schedule is covered, show the lowest projected balance and its date. With incomplete inputs, qualify the result and request the most useful missing detail.
- **Calendar** groups overdue, upcoming and settled events. Offer **Record payment** for money already paid outside FinLife. Dismissing a reminder keeps the bill. **My money** groups cash, income, investments, debts, insurance, subscriptions, other expenses and goals. Provide dedicated Investments and Liabilities views with dates, source and freshness.
- **Reports** holds the proposed summaries below. Keep account, active sessions, export, deletion and diagnostics in the profile menu. For M2, place **What if?** next to planning, Documents beside the related instrument, and **Help and Support → My Tickets** in the profile menu. Keep tickets personal. News, model configuration and the advisor are optional paths.
- Default to **Individual**. Only accepted members can switch to **Family**. Keep the scope visible on every detail, print preview and confirmation. In Family, replace My money with **Shared items**. Show Manage members only to eligible admins. Switching views clears old results and drafts before fetching the new scope. Never display a private value while loading the family view.
- Personal items start private. Separate **Show this item to family** from **Set aside for a family bill**. Offer **Promise an amount** with no account required. Preview the fields before sharing, explain downloaded copies, and offer **Stop sharing** on the item. Recalculate current and historical family views after access changes.
- A proposed **Hide amounts** control masks values in headings, labels, tooltips, tables and assistive text. Hide revealing chart geometry too. Confirm before revealing or exporting. This is a viewing aid. Backend permissions govern access.

## Reports people can use

| Suggested report | Main visual and explanation | Next action |
| --- | --- | --- |
| Monthly cash flow | Ranked bars for spending and investments with the exact INR amounts. Explain the change from the preceding comparable period. Include passive income once. | Inspect a category or correct an entry. |
| Cash until payday | Dated cash steps, zero line, first projected gap, minimum cash and the receipts that arrive too late. Offer a date range if payday is missing. | Review a due date or assign eligible funds. |
| Net worth and debt | Dated assets less liabilities, gaps in history, holdings missing a value and upcoming rate resets. Separate confirmed instalments from estimates. | Update a dated balance or inspect the lender schedule. |
| Family commitments | Received and pledged amounts by due date, remaining gap, payer and goal progress. Only currently visible contributions and designated funds count for coverage. | Preview a promise or review a shared bill. |
| Scenario comparison · M2 | A shared time axis for current plan and altered plan, with exact differences and the first affected event. Show any period beyond supported assumptions as incomplete. | Adjust an assumption or exit without changing records. |

**Start with one monthly template.** Reuse the dashboard for the remaining views until the separate reports are approved. Show the period, scope, currency, generation date, missing inputs, source dates and a path to the calculation. Generate plain-language explanations from verified figures so they also work offline. Compare like periods only. Suppress trend claims when coverage differs.

**Preview and export.** Use a readable on-screen table first. Offer a printable PDF for reading and a CSV of the selected authorized rows for analysis, subject to A4. For a summary-only selection, exclude transaction rows in both formats. Distinguish this selection from a full account export. Require recent authentication and recheck permissions at generation and download. Discard expired previews. Warn that a downloaded copy cannot be recalled. Keep personal data out of filenames, diagnostic reports and links.

**A useful later experiment.** Ask “What changed since my last forecast?” Show the largest verified differences between a saved projection and confirmed events, such as a delayed invoice. Only compare currently authorized facts, distinguish changed assumptions from actual payments and omit any unexplained remainder from causal claims. Estimate snapshot storage and retention before adding this to scope.

## Visual and interaction guidance

Use the proposed React shell, local CSS and locally bundled Chart.js in the [Foundation LLD](foundation-lld.md). Start with native controls and shared components for the scope selector, amount field, record status, explanation, chart with table, contribution preview and report header. A small offline component set fits this POC. Evaluate an accessible, locally bundled component library only where native interactions fall short.

| Element | Recommendation |
| --- | --- |
| Palette | Ink `#123639` on warm white `#F4F7F3`. White on teal `#006C62` for primary actions. Ink on amber `#FFD382` for help. Rust `#A23821` for gaps, blue `#2D609A` and violet `#604BAD` for comparisons. Always add text, shapes or patterns. |
| Type and amounts | Locally bundled Open Sans with Noto Sans fallback for ₹ and appropriate script fonts when localized. Use 16 px body text, 14 px supporting text and 28–40 px key figures. Right-align numeric columns with tabular digits. Use ₹24,85,000 and 5 Dec 2026. Show paise when relevant. Expand EMI, SIP and FD on first use. |
| Layout | Four primary destinations with labels on mobile. Stack the answer, action, due items and chart. Put chart and events side by side when width allows. Use 8 px spacing increments, 16 px phone margins and at least 44 × 44 px interactive areas. |
| Charts | Use solid lines for observations, dashed steps for future cash, distinct patterns for scenarios and labelled amounts for contributions. Show today, zero and the first gap. Keep a text summary and keyboard-accessible table beside each chart. Never interpolate a missing month or treat it as zero. |
| Accessibility | Target WCAG 2.2 AA. Check keyboard and screen reader flows, visible focus, 200% text zoom, reflow at 320 CSS px, reduced motion and grayscale printing. Put errors beside fields and preserve safe drafts after recoverable failures. Reserve space for longer translated labels. |
| Feedback | Use “No history yet”, “Balance last updated 9 days ago”, or “Add a date to include this income”. When access changes, clear the view and offer to refresh. Do not reveal which private item was removed. Never display a made-up all-clear, performance score or investment recommendation. |

See the [product experience review](product-experience-review.md) for the mobile walkthrough and proposed acceptance cases.

## Walkthrough before approval

Use synthetic records in a moderated review. Include first-time budgeters, an irregular earner, a family contributor and someone who uses assistive technology. These are proposed research targets. No usability session has run.

1. Ask five participants to enter the mobile example without help. Aim for at least four to reach the partial forecast within two minutes and explain why ₹2,000 is missing.
2. Show page 1. Ask when cash first runs short and why month-end cash is positive. Aim for four of five to name 5 December, ₹10,000 and the late receipt. Verify the same dates and values in the table and calendar.
3. Show page 2. Ask what changes when the ₹5,000 promise is confirmed. The projected gap becomes ₹5,000 and today's gap stays ₹25,000. Everyone should be able to identify what will be shared. Any unintended disclosure blocks release.
4. Ask participants to interpret the missing November point and generate an Individual report. Verify a keyboard-only route, readable narrow-screen output and no family leakage after scope changes. Revoke a shared item between preview and download. Block the stale file or regenerate from current access.
5. In M2, compare ₹12,000 opening cash less ₹7,000 rent with a further ₹6,000 class fee. Confirm the projected ₹1,000 gap, then exit and verify the original ₹5,000 remains. Repeating the scenario must yield the same figures.

Capture misunderstandings, time, access failures and corrections. Record actual results separately from the [planned acceptance cases](../02-plan/completion-tracker.csv). Add cases for newly accepted report formats, amount masking and accessibility when scope is agreed.

## Portfolio and mind map · M3 implementation

The Investments and Liabilities tabs use the concept pack's dark teal summary, white surfaces and amber accents. The ring compares known amounts across all types. The adjacent list repeats the values and percentages in text. Missing values are counted separately. A zero or unknown total has no percentage breakdown.

Choose a type in the allocation list or filter, then search by name or type. These controls narrow the rows only. Selecting a row opens dated details, activity and the underlying record. Stale balances retain their observation date and a visible status.

The mind map keeps the person or family at the centre on wide screens and above the branches on narrow screens. Record groups show five cards per page. Search checks the entire visible dataset before pagination. The existing family sharing boundary applies.

[Browser coverage](../../frontend/tests/screens.spec.ts) includes 24 synthetic holdings across three types, a missing valuation, filtering, record details, paging and search beyond the current page.

## Home financial picture · BR-02

The personal overview uses the existing dashboard response. Its headline cash risk stays above six linked views and an India news panel. Detailed forecast and upcoming commitments precede the planning tools.

- Asset mix uses known gross assets. Accounts, investments, real estate and other assets are mutually exclusive.
- Investment mix groups EPF, PPF, NPS and pension schemes under retirement. When more than four groups exist, the last bar combines all groups after the largest three. The full list remains available under All investments.
- Retirement and stock charts show subsets of investments. Stock percentages compare the three largest valued stocks against all valued stocks. These balances must never be added a second time.
- Property and land show full recorded market values. Equity deducts linked liabilities once. Missing linked balances suppress the equity split. Unlinked debt remains in overall liabilities.
- The step chart uses the same daily cash series and horizon as the detailed forecast. Missing amounts stay unknown. The detailed table provides dated values.
- Watch topics reflect record types and are distinct from headlines. Headlines load on request using the public India news query. A selected story opens the existing impact review with the headline prefilled. The hosted approval flow remains unchanged.

[Responsive captures](../05-test/home-canvas/) · [Browser acceptance checks](../../frontend/tests/screens.spec.ts)
