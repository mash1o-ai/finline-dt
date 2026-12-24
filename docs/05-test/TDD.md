# FinLife test design and test-driven development

This document defines planned verification for M0 → M1 → M2. The [completion tracker](../02-plan/completion-tracker.csv) contains the canonical 66 product stories and acceptance cases. The [M0 plan](../02-plan/README.md#m0-application-foundation) owns the six foundation checks. The [HLD](../03-design/HLD.md) describes system boundaries and the [LLD](../03-design/foundation-lld.md) describes contracts. The M1 cases below are test designs. The story tracker records executable tests and results as they become available.

## Test workflow

1. Select an approved work item and identify its observable outcome. Write a focused test against the normal entry point using synthetic data.
2. Run it and confirm that it fails for the expected missing behavior. Resolve unrelated setup errors before implementing.
3. Implement the smallest behavior that passes. Rerun the focused check and affected regression tests. Refactor with the tests passing.
4. For product cases, register the callable selector under `automation_test` and capture completion evidence in the existing tracker. Use its supported dotted unittest entry point to invoke pytest or Playwright checks when needed. Record M0 results in the Evidence Pack against the foundation work item IDs.

## Test layers and fixtures

| Layer | Primary coverage | Fixture strategy |
| --- | --- | --- |
| Unit | Cash arithmetic, rule selection, allocation and scenario differences | Explicit dates, integer paise and a controlled clock |
| API and persistence | Sessions, authorization, transactions, migration, retries and reports | Fresh SQLite database per test or isolated transaction. Use separate synthetic members and operator identities. |
| Browser | Offline startup, onboarding, keyboard navigation, forecast explanation, visibility changes and support status | Seeded accounts, deterministic viewport and clock, independent browser contexts |
| Provider contract | Normalization, consent, timeouts, backoff and missing evidence | Recorded synthetic adapter responses. Block external traffic in the offline suite. |

## M0 foundation checks

| Item | Exercise | Expected evidence |
| --- | --- | --- |
| M0-01 Frontend | Open installed build offline and attempt a protected route signed out. Sign in using a synthetic account. | Bundled UI renders without remote requests. Protected placeholder opens only after sign-in. |
| M0-02 Backend | Check health, sign in, call a protected endpoint and then call it without the session. | Health response is sanitized. Protected data returns only for the authenticated owner. |
| M0-03 Database | Migrate clean SQLite, seed two owners, back up and restore. When there is a prior schema, upgrade its fixture as well. | Schema revision, account identities, ownership and constraints survive. A failed migration does not start the upgraded service. |
| M0-04 Security | Compare two accounts. Test missing request forgery protection, expired sessions and reuse after sign-out. | Changes fail without the required protection. Cross-account reads are denied and expired or revoked sessions return 401. |
| M0-05 Diagnostics | Trigger a synthetic failure and inspect the UI and service logs. | Request reference matches. Credentials, session tokens and financial values are absent from diagnostics. |
| M0-06 Handoff | Run lint, build, API and browser smoke checks from a clean checkout with outbound networking off after setup. | Record the accepted commit, migration revision, commands and results for M1 integration. |

## M1 personal and family regression

| Requirements | Scenario and expected result |
| --- | --- |
| BR-01/02/03/04/08 | With ₹20,000 available and a ₹30,000 rent bill before a ₹15,000 receipt, show the first ₹10,000 gap on the bill date. Calendar and dashboard agree. With unknown starting cash, show an incomplete forecast. With a known zero, calculate the gap from zero. |
| BR-01/03/04/08 | Apply ₹3,000 against a ₹5,000 bill and retry the submission. The remaining amount is ₹2,000 and the payment is counted once. A different amount under the same request key returns a conflict. |
| BR-02/08 | Compare October and December observations with November missing. The chart and its accessible table preserve the gap. Resolve a dated loan reset against the effective rule and keep prior dated values reproducible. |
| BR-09/10/11 | Share a ₹50,000 balance for viewing only. It contributes once to shared net worth and leaves bill funding unchanged. After revocation, the owner retains access and the family view excludes it. |
| BR-10/12 | Create an export before revoking access and open the download afterward. The old content is withheld. Check dashboard totals, direct URLs and download routes as an unrelated account. |

### M1 test execution by slice

Use the [implementation order](../04-develop/m1-implementation-plan.md#build-order) and the tracker for the steps, expected result and test level of all 42 cases. Run the slice's registered checks plus any prerequisite regression checks before advancing. Test through the same service and browser routes used by the app.

| Slice | Canonical cases | Fixtures and checks |
| --- | --- | --- |
| 1 · Accounts and membership | TC-12-01, TC-12-05, TC-09-02 | Seed owner, intended member and unrelated account in independent sessions. Try wrong recipient, expiry and repeat acceptance. Compare the membership count and test access after departure. |
| 2 · Inventory and grants | TC-01-01 through TC-01-07, TC-10-01 | Seed a dated mixed portfolio, unknown valuation, refund, partial receipt, FD maturity and chit payout. Verify classification, single-counted cash and owner versus family API responses. |
| 3 · Calendar and allocation | TC-04-01 through TC-04-02, TC-03-01 through TC-03-03 | Freeze the clock. Include month-end rollover, dismissal, closure, partial payment, late income and competing assignments. Retry a settlement with an identical key and then a changed amount. Confirm stored totals and 409 for changed reuse. |
| 4 · Forecast and rules | TC-08-01 through TC-08-08 | Use a fresh ledger with dated opening balances and approved synthetic rules. Test missing and zero inputs, horizons, partial receipts, FD principal split, interval edges, fixed and floating reset, and verified lender revision with prior history retained. |
| 5 · Individual Dashboard | TC-02-01, TC-02-02, TC-02-06, TC-02-07, TC-02-09, TC-02-10 | Assert exact amounts and dates in payload, chart table and explanation. Check keyboard access to horizon, explanation and table. Check investment freshness and confirm that unused credit and estimated dues have separate labels. |
| 6 · Joint records and shared planning | TC-11-01 through TC-11-02, TC-03-04, TC-09-01 | Count a joint instrument once. Try an unauthorized edit, then verify the allowed edit records actor and timestamp. Assert the received-only and projected gaps and verify absence of the original income source. |
| 7 · Family Dashboard and account controls | TC-02-03, TC-02-04, TC-02-05, TC-02-08, TC-10-02, TC-12-02, TC-12-03, TC-12-04 | Open both dashboards in separate browser contexts. Revoke while the report and a pending export are open. Revalidate, inspect tables, tooltip data, drill-down and download. Delay the old-scope response during a switch and confirm it cannot repopulate the new view. Verify deletion against the approved policy and run the full journey offline after setup. |

**Migration and repeatability.** Create databases at a clean install and at M0 `0001` with synthetic accounts. Migrate both to head, rerun migrations and restore a backup. Verify account IDs, owner access, financial totals and constraints after upgrade and restore. Compare two runs of a forecast with identical inputs and rule versions. Check that no network request is needed after dependency setup.

**Evidence.** Keep each `automation_test` empty until its executable test exists. Register it with the current validation gate, record test and migration results and check the changes on the M1 revision under review. If a fixture depends on an unapproved retention, rounding or cash ordering rule, record the decision as pending before asserting the final result.

## M2 integration regression

These are release targets. The current personal simulator uses a six-month horizon. The 30/90-day scenario comparison below remains a target.

| Requirements | Scenario and expected result |
| --- | --- |
| BR-05/13 | Upload the same synthetic statement twice. Review one candidate and confirm one write. A family member who can see the instrument receives neither the document nor its passages. |
| BR-06/08 | Add a ₹6,000 expense on day 45 to an authorized scenario with ₹5,000 available on that date. The 90-day comparison shows a ₹1,000 gap and the 30-day view excludes that event. The saved plan stays intact. |
| BR-07/13/14 | Decline hosted model consent. Assert that the adapter receives no financial context. Revoke an authorized document and verify new retrieval and citation results exclude it. |
| BR-15 | Fail a price refresh after one good quote. The last valid quote retains its timestamp and displays stale status under the approved freshness rules. Manual valuation remains usable. |
| BR-16 | Retry ticket creation and confirm a single requester ticket. Verify the assigned operator may act, an unrelated operator cannot, and the requester cannot read operator notes. |

Before accepting M1, rerun M0 checks. Before accepting M2, rerun M0 and M1 checks, exercise provider failures and verify the release rollback procedure. Record actual results separately from planned outcomes.

## M2 story acceptance matrix

See [all M2 user stories](../02-plan/m2-user-stories.md) for scope and [runtime contracts](../03-design/foundation-lld.md#implemented-m2-contracts) for the local pilot.

BR-05 has five parent cases plus [document workflow checks](#document-workflow-checks). BR-06 adds two scenario tests and a mobile comparison flow. BR-14 adds profile switching, hosted refusal and family scope tests. BR-13 covers page citations, inaccessible evidence and revocation during retrieval. BR-15 covers listing identity and valuation refresh in [inventory tests](../../tests/test_inventory_acceptance.py) with a [mobile price workflow](../../frontend/tests/inventory.spec.ts). BR-07 adds six registered cases and a [mobile comparison](../../frontend/tests/documents.spec.ts) verifying that ₹60,000 less ₹10,000 and a page-three ₹500 fee falls below a ₹50,000 buffer. Missing fees prevent ranking. BR-16 adds three [support cases](../../tests/test_inventory_acceptance.py), a [two-account mobile flow](../../frontend/tests/foundation.spec.ts) and [migration and deletion tests](../../backend/tests/test_migrations.py). All 24 cases have registered selectors. Release review remains open. Use the [tracker](../02-plan/completion-tracker.csv) for status and automation selectors and the [M2 build order](../04-develop/m2-implementation-plan.md) for dependencies. The [Swagger proposal](../03-design/m2-openapi.yaml) carries matching story IDs. Start each case red and record actual results only after implementation.

| Slice | Story and case | Level | Fixture and action | Required result |
| --- | --- | --- | --- | --- |
| 1 | US-05-01 · TC-05-01 | integration | Upload an illustrative loan statement with a readable EMI and an unreadable balance. Check source lines and correct missing values before confirmation. | Show the source and candidate EMI, leave the balance unconfirmed and change no record before confirmation. Keep unconfirmed fields out of balances and cash flows. |
| 1 | US-05-02 · TC-05-02 | integration | Confirm one statement and re-upload it, then review a newer statement for the same loan. Import a later structured eCAS with changed equity and bond rows, then retry. | Keep one loan and one set of occurrences and preview the newer statement as an update. Update both ISINs once, retain absent positions and block conflicting same-day values. |
| 1 | US-05-03 · TC-05-03 | e2e | Upload a home loan statement from Documents, first without an instrument and then with the correct loan selected. Search by filename, filter by type, download and delete the source after approval. | Block save without a link, then display the document in Documents and only on that home loan. Keep one primary link per original and preserve independently confirmed plans after file deletion. |
| 1 | US-05-04 · TC-05-04 | access-control | Share a loan with family and attach a private statement. Open the loan as another family member. Try accessing plans and offers from another account and decline external card search. | Show the shared loan and deny access to the statement, including its title and download. Return no private results and issue no search on refusal. |
| 1 | US-05-05 · TC-05-05 | e2e | Upload a linked statement with a readable EMI and unreadable balance. Review payslip, policy, receipt, EMI, warranty and card examples in docs/02-plan/m2-user-stories.md. | Show extraction status and cite the EMI. Flag the missing balance and require confirmation before updating records. Post net salary once, stop premiums at payment term, count purchases once, show expiry reminders and rank reviewed offers without posting a purchase. |
| 2 | US-06-01 · TC-06-01 | integration | Run a scenario that removes salary for six months and rerun with identical inputs. | Preserve the baseline, show the first affected gap and return identical results on rerun. |
| 2 | US-06-02 · TC-06-02 | unit | Add an extra ₹6,000 outflow to a baseline with ₹5,000 projected cash before that outflow. | Show a ₹1,000 gap on the expense date and ₹6,000 lower forecast cash. |
| 3 | US-14-01 · TC-14-01 | integration | Run the same authorized snapshot using two compatible profiles. | Show the active model and preserve deterministic forecast totals. |
| 3 | US-14-02 · TC-14-02 | access-control | Select a hosted profile and decline financial data sharing. | Send no financial context or excerpts and use no hosted fallback. |
| 3 | US-14-03 · TC-14-03 | access-control | Analyze a family forecast with a disclosed pledge backed by a private account. | Include the shared pledge and exclude the private account. |
| 4 | US-13-01 · TC-13-01 | integration | Index a statement with its EMI on page 2 and no early-closure fee. Ask about both. | Cite page 2, flag the missing fee, and leave the loan unchanged. |
| 4 | US-13-02 · TC-13-02 | access-control | Share a loan but keep its statement private. Query as another family member. | Return no private text, citations, or derived excerpts. |
| 4 | US-13-03 · TC-13-03 | integration | Upload a supported document with an unreadable page. | Identify partial or failed indexing and avoid citing unreadable content. |
| 5 | US-15-01 · TC-15-01 | integration | Refresh the quote for 20 listed REIT units from ₹350 to ₹360. | Change the value from ₹7,000 to ₹7,200 and preserve units and cost basis. |
| 5 | US-15-02 · TC-15-02 | integration | Refresh a confirmed exchange listing, then disable networking. | Exclude same-symbol alternatives and retain the last quote with its age or allow manual valuation. |
| 6 | US-07-01 · TC-07-01 | integration | Ask why a displayed shortfall occurs and compare with the dashboard snapshot. | Return the same amount and date and identify the authorized inputs and assumptions. |
| 6 | US-07-02 · TC-07-02 | access-control | Ask from a family context for the salary linked to another member's contribution. | Explain the declared contribution without disclosing salary, source or related private values. |
| 6 | US-07-03 · TC-07-03 | integration | Load permitted feed items for a held security and an unrelated same-symbol listing on a different exchange. | Match only the correct listing and show the source, date, relevance and original link. |
| 6 | US-07-04 · TC-07-04 | access-control | Retrieve a benchmark story for a private floating-rate loan and inspect family output, provider request and the loan forecast. | Keep the story personal, omit financial details from the provider request and leave the loan rate and EMI unchanged. |
| 6 | US-07-05 · TC-07-05 | e2e | Ask the configured advisor to compare a loan prepayment with retaining ₹50,000. Include a statement fee on page 3. | Identify the model, cite page 3 and compare deterministic scenarios without changing records. |
| 6 | US-07-06 · TC-07-06 | e2e | Repeat the prepayment question with an unreadable fee or missing scenario input. | Explain the gap and avoid ranking options when it could change the outcome. |
| 7 | US-16-01 · TC-16-01 | e2e | Submit a ticket, retry it, reply and resolve it from the assigned operator account, then request reopening as the requester. | Show one ticket reference, the in-app response notification, resolution history and reopen request. |
| 7 | US-16-02 · TC-16-02 | access-control | Open a ticket as its requester, as an unrelated family admin and as an unassigned operator without ticket scope. | Show only requester-visible messages to the requester and deny access to users and operators outside ticket scope. |
| 7 | US-16-03 · TC-16-03 | integration | Preview and attach a sanitized request reference to a ticket, then inspect it from the operator account. | Store only allowlisted diagnostic fields. Resolve the request reference without granting access to private financial records. |

### Additional checks before accepting a slice

- **Fixtures.** Freeze time. Seed an owner, a family member, a separate family admin, an assigned operator and an unrelated operator. Use synthetic files, deterministic adapter responses and a network-denied browser. Capture outbound attempts and assert both destination and payload allowlists.
- **Backend.** Put calculation and service tests in `backend/tests/` and registered cross-feature cases in `tests/`. Run simultaneous confirmations and competing edits. Interrupt a worker after leasing a job. Assert one committed result after retry, no orphaned file and no baseline change after rejection or scenario execution.
- **Authorization.** Revoke access between enqueue and completion, retrieval and response, and preview and download. Verify no title, citation, amount or internal note through lists, direct URLs, cached results, search, audit or notifications. Test stale CSRF, foreign scopes, changed payload on key reuse and session replacement.
- **Browser.** Add Playwright specs under `frontend/tests/` and register them in the existing testMatch list. Exercise keyboard navigation, 320 px with enlarged text, 375 px and 1366 px. Verify current scope, focus recovery, status announcements, chart tables, missing values, retry and refresh after confirmation. Verify exports remain scoped.
- **API and migration.** Compare served operations with the approved subset of the draft. Validate successes, errors, CSRF, cookie names, request IDs and empty 204 bodies. Test a clean database, populated 0009 upgrade, restart and rollback with paired private files. Verify the 42 existing M1 cases, both Compose profiles and offline Swagger before promotion.
- **Evidence.** Attach a synthetic report, operation IDs, test selector, commit, CI run and unresolved risks to each slice. Fail acceptance on unexplained changes to M1 balances or unauthorized disclosure. Record durations for parsing, indexing and scenario runs before agreeing performance limits.

## Document workflow checks

Use synthetic owners, a separate account and isolated databases. The [acceptance suite](../../tests/test_inventory_acceptance.py) checks server effects. The [mobile flows](../../frontend/tests/documents.spec.ts) exercise the built UI at 375 pixels. The tracker keeps one primary selector per parent story. The [gate](../../scripts/validate_features.py) registers the additional import cases.

| Parent | Fixture and action | Expected observation | Existing coverage |
| --- | --- | --- | --- |
| TC-05-02 | Reconcile a later eCAS with 12 equity units worth ₹1,200 and four bond units worth ₹440. Repeat. | Two positions totalling ₹1,640. Older entries cannot overwrite them. A missing row leaves its holding intact. | `test_portfolio_import` |
| TC-05-03/04 | Relink or delete a file and inspect from a second account. | Original inaccessible to other users. Previously approved financial activity and warranty history survive source deletion. | `test_document_link`, `test_document_privacy`, `test_document_plans` |
| TC-05-01/05 | Review ₹1,00,000 gross, ₹20,000 employee deductions and ₹6,000 employer EPF. Also submit an existing salary occurrence. | One ₹80,000 net receipt in the first case. Settle the matching occurrence once in the second. | `test_payslip_import`, `test_saved_payslip` |
| TC-05-05 | Preview ₹400 premiums for 24 payment months and 120 coverage months. Revise from the second quarterly payment. | 24 monthly, 8 quarterly or 2 annual bills. Quarterly total ₹3,200. Replace seven future bills. Reject payment term beyond coverage. | `test_document_plans` |
| TC-05-05 | Compare a settled ₹75,000 receipt with a separate ₹13,000 purchase, ₹1,000 down, 12 months at 0%. | Paid bill has zero remaining. Financing posts ₹12,000 principal and 12 × ₹1,000 plus deposit, with no second full-price debit. | `test_document_plans` |
| TC-05-03/05 | Upload a receipt with warranty ending today. | Home shows expiry today. Standalone warranty cannot expire before purchase. | Mobile receipt flow and `test_document_plans` |
| TC-05-04/05 | Deny search, try a different account and submit an unmatched name. Then consent with a matching public name using mocked HTTPS. | Zero provider calls before valid consent. Search URL includes product and excludes balance and instrument ID. | `test_document_plans` |
| TC-05-05 | Compare ₹20,000 at 5% capped at ₹500 against two points per ₹100 at ₹0.50 each, both with ₹5 fees. | Rank ₹495 then ₹195. Exclude expired, below-minimum, wrong category and ineligible EMI offers. | `test_document_plans` and mobile ₹3,000 cashback example |

**Outstanding release checks.** Exercise the exact reminder boundaries at −31, −30, +7 and +8 days relative to expiry, edited or partially settled premium replacement, simultaneous confirmations on PostgreSQL, backup restoration with deletion replay, real issuer layouts using sanitized samples and provider outages. Keep automated search tests isolated from live networks. The pilot checks above do not close these release gates.
