# FinLife test design and test-driven development

This document defines planned verification for M0 → M1 → M2. The [completion tracker](../02-plan/completion-tracker.csv) contains the canonical 66 product stories and acceptance cases. The [M0 plan](../02-plan/README.md#m0-application-foundation) owns the six foundation checks. The [HLD](../03-design/HLD.md) describes system boundaries and the [LLD](../03-design/foundation-lld.md) describes contracts. Application tests await implementation approval.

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

## M2 integration regression

| Requirements | Scenario and expected result |
| --- | --- |
| BR-05/13 | Upload the same synthetic statement twice. Review one candidate and confirm one write. A family member who can see the instrument receives neither the document nor its passages. |
| BR-06/08 | Add a ₹6,000 expense on day 45 to an authorized scenario with ₹5,000 available on that date. The 90-day comparison shows a ₹1,000 gap and the 30-day view excludes that event. The saved plan stays intact. |
| BR-07/13/14 | Decline hosted model consent. Assert that the adapter receives no financial context. Revoke an authorized document and verify new retrieval and citation results exclude it. |
| BR-15 | Fail a price refresh after one good quote. The last valid quote retains its timestamp and displays stale status under the approved freshness rules. Manual valuation remains usable. |
| BR-16 | Retry ticket creation and confirm a single requester ticket. Verify the assigned operator may act, an unrelated operator cannot, and the requester cannot read operator notes. |

Before accepting M1, rerun M0 checks. Before accepting M2, rerun M0 and M1 checks, exercise provider failures and verify the release rollback procedure. Record actual results separately from planned outcomes.
