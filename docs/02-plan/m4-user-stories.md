# M4 — Business and self-employed financial management

**Next milestone · Planned.** [BRD scope](../01-requirements-gathering/BRD.md#m4-planning-addendum). Each row pairs a proposed user story and acceptance case with the feature of the same number. No implementation, target date or release sign-off is implied.

## P0 · Separate money and reconcile records

| Feature | Owner story | Acceptance case |
|---|---|---|
| M4-01 · Income profiles and business/personal separation | US-M4-01 · As a sole proprietor I can choose business income alone or combine it with other income profiles and select the context for each record. | TC-M4-01 · Start without salary. Move ₹10,000 from business to personal as a linked drawing. Both cash balances update once. Revenue and operating costs stay unchanged. A family administrator cannot see the business record. |
| M4-02 · Business income and expense classification | US-M4-02 · I can classify sales, service fees, rent, stock purchases, equipment, borrowing and drawings separately, including reviewed imports. | TC-M4-02 · Record ₹80,000 sales and ₹25,000 shop rent. A loan receipt does not increase revenue. Correct a misclassification and verify the ledger, dashboard and exports agree without a second cash movement. |
| M4-03 · Receivables, payables and partial settlements | US-M4-03 · I can track each customer and supplier invoice by reference, due date, outstanding amount and ageing. | TC-M4-03 · Collect ₹15,000 against ₹45,000 and pay ₹20,000 against ₹70,000. Leave ₹30,000 receivable and ₹50,000 payable. Replay both payments without duplication. Forecast only the unpaid amounts and flag overdue balances. |

## P1 · Understand performance and plan ahead

| Feature | Owner story | Acceptance case |
|---|---|---|
| M4-04 · Profitability and working capital dashboard | US-M4-04 · I can reconcile cash, revenue, cost of sales, operating expenses, profit and working capital for a selected period. | TC-M4-04 · With only ₹60,000 cash, ₹45,000 receivables and ₹70,000 current liabilities, working capital is ₹35,000. Show the accounting basis and flag incomplete profit inputs. Never label cash surplus as profit. |
| M4-05 · Business cash-flow simulations | US-M4-05 · I can model a sales decline, delayed collections, equipment purchases or hiring without changing my records. | TC-M4-05 · Starting with ₹60,000, pay ₹70,000 on day 2 and collect ₹45,000 on day 5. Show a ₹10,000 gap and ₹35,000 closing cash on day 30. Delay collection 60 days and show −₹10,000 at day 30. Preserve the original schedule. |
| M4-06 · Business-aware AI financial assistant | US-M4-06 · I can ask whether I can pay suppliers or withdraw money safely under a selected scenario. | TC-M4-06 · Explain the day 2 gap using permitted invoices, dates and calculated amounts. Identify uncertain collections. Switch scope or revoke access during retrieval and suppress stale answers. No automatic transfers. |

## P2 · Tax and consolidation

| Feature | Owner story | Acceptance case |
|---|---|---|
| M4-07 · GST and business taxation | US-M4-07 · I can review applicable GST, eligible input credits, TDS, advance tax and business tax estimates by period. | TC-M4-07 · Apply independently reviewed, effective-dated Indian rules. Withhold unsupported estimates for missing evidence or unknown eligibility. Preserve earlier rule versions. Never apply the salary-only calculator to business income or file automatically. |
| M4-08 · Multiple businesses and consolidated reporting | US-M4-08 · I can switch between businesses and compare permitted personal and business totals. | TC-M4-08 · Transfer ₹20,000 between two owned businesses. Retain both ledger entries and eliminate the matched transfer from consolidated flows. Flag unmatched entries. Removing access excludes that business from totals, exports and AI context. |

## Dependencies and decisions

Build M4-01 before classification and settlement. Use those records for M4-04 and M4-05. M4-06 explains the same deterministic calculations. M4-07 and M4-08 depend on reliable entity attribution and reconciliation. Preserve existing personal records until the owner confirms reassignment.

Confirm the initial legal entity types, profit recognition basis, inventory costing, tax rule reviewers and ownership treatment before implementation. The sole proprietor examples are proposed test fixtures.
