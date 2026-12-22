# M1 UI approval record

**Decision requested · 22 December 2026**

Approve the refreshed UI for local, synthetic-data use on `phase-1-personal-family-planning`. Engineering recommends local review. Product owner approval is **pending**. This record supplements the [original local sign-off](m1-signoff.md) and does not authorize hosted customer data, production deployment or M2.

## Evidence for the decision

| Check | Local result | What the result establishes |
| --- | --- | --- |
| Feature coverage | 42/42 registered acceptance cases passed | Nine BR groups across seven delivery slices. 41 tracker stories complete. US-12-03 passed locally and stays blocked for hosting. |
| React | Production build and 3/3 unit tests passed | TypeScript, bundled assets, initial render, INR input and CSV handling |
| Chromium | 15/15 scenarios passed | [14 screen states at 1366 and 375 px](../05-test/m1-screen-review.md), 320 px with enlarged text, keyboard navigation, family privacy, cross-tab logout and offline Swagger |
| Backend | 29/29 pytest cases passed | Session controls, development setup, migrations, route registration and response documentation |
| API contract | OpenAPI 3.0.3 valid. 637 responses checked, successful calls for 70/70 operations across 57 paths | [API guide](../04-develop/m1-api.md), [contract audit](../../scripts/check_m1_api.py) and [supplemental test](../../tests/test_m1_api_contract.py) |

Review the [desktop](../05-test/ui/m1-screen-desktop.jpg) and [mobile](../05-test/ui/m1-screen-mobile.jpg) captures against the [design proposal](../03-design/ui-design-pack.md). Browser scenarios sample workflows. The acceptance matrix also relies on service and calculation tests. A passing row does not mean every branch was manually exercised on screen.

## Container verification

Reviewed application revision [01bd8f1](https://github.com/mash1o-ai/finline-dt/commit/01bd8f180f8917fa9e1b3d5357d31ded04de8f5b) using rebuilt Nginx and Python images. Both stacks passed the [container smoke test](../../backend/tests/container_smoke.py) with `FINLIFE_TEST_M1=1` in isolated Compose projects. The tests provisioned synthetic accounts and exercised sessions, sign-out, diagnostics, loan creation, three instalments, dashboard balances and forecast events.

| Deployment | Additional checks |
| --- | --- |
| SQLite over HTTP | OpenAPI 3.0.3 validated through Nginx. Swagger advertised 57 paths, 70 operations and the local session cookie. |
| PostgreSQL 16 over HTTPS | The same schema checks passed with the secure session cookie. Plain HTTP returned 303 with the query intact. The smoke test passed again after database restart using the existing account. |

The local Docker disk required [staged migration](docker-postgresql.md#local-verification-on-a-small-docker-disk). Test certificates, containers and test volumes were removed.

GitHub Actions passed for `01bd8f1` in both [Feature validation](https://github.com/mash1o-ai/finline-dt/actions/runs/51124230819) and [FinLife foundation and M1](https://github.com/mash1o-ai/finline-dt/actions/runs/51124230870). The PostgreSQL job completed the single-command Compose startup, HTTPS login, redirect and restart checks. The foundation job passed the OpenAPI audit, browser suite and SQLite Compose checks.

## Product owner walkthrough

Use two synthetic accounts and a disposable local database. The links open relevant automated examples. Record any mismatch with the story ID, viewport and request ID. Exclude credentials and financial data.

| Slice | Browser evidence | Manual acceptance task |
| --- | --- | --- |
| 1 | [Account and family access](../../frontend/tests/families.spec.ts) | Sign in as two people. Check recipient identity, accept an invitation, transfer admin and leave. Sign out with Account open in another tab. |
| 2 | [Inventory and sharing](../../frontend/tests/inventory.spec.ts) | Enter a dated holding, renewal, receipt and insurance premium. Share one item. Check that the other items and notes remain private. |
| 3 | [Calendar and funding](../../frontend/tests/calendar.spec.ts) | Assign one income source to two bills. Record a partial payment and dismiss the reminder. Check the remaining due amount and priority. |
| 4 | [Forecast and loans](../../frontend/tests/forecast.spec.ts) | Compare 30 and 90 days. Preview and save a dated EMI revision. Check the schedule, Calendar and Forecast. Review missing assumptions. |
| 5 | [Personal dashboard and reports](../../frontend/tests/screens.spec.ts) | Check cash and net worth separately. Move the chart selector across a bill date. Inspect investments, liabilities, report period, CSV and print preview. |
| 6 | [Joint planning](../../frontend/tests/family-planning.spec.ts) | Preview a pledge and mark it received. Check both funding gaps. Confirm ownership, payer, edit permission and history for a linked item. |
| 7 | [Family dashboard and account controls](../../frontend/tests/retention.spec.ts) | Switch scopes and revoke a grant. Refresh the family dashboard and request an export. Test deletion only on a disposable local account after admin transfer. |

Additional checks cover [card, maturity and goal entry](../../frontend/tests/guided-cash.spec.ts) and [navigation, Swagger and session changes](../../frontend/tests/foundation.spec.ts).

## Story and test register

Snapshot of the [completion tracker](../02-plan/completion-tracker.csv) at review. The tracker owns status, expected outcomes and automation selectors. Each link below opens the test module. The local result refers to the registered case.

| Slice | Requirement | Story | Capability | Test | Local result |
| --- | --- | --- | --- | --- | --- |
| 2 | BR-01 | US-01-01 | Track accounts, investments, insurance, assets and liabilities | [TC-01-01](../../tests/test_inventory_acceptance.py) | Pass |
| 2 | BR-01 | US-01-02 | Save custom and incomplete records | [TC-01-02](../../tests/test_inventory_acceptance.py) | Pass |
| 2 | BR-01 | US-01-03 | Track income and goals | [TC-01-03](../../tests/test_inventory_acceptance.py) | Pass |
| 2 | BR-01 | US-01-04 | Record partial invoice receipts | [TC-01-04](../../tests/test_inventory_acceptance.py) | Pass |
| 2 | BR-01 | US-01-05 | Record one-off refunds | [TC-01-05](../../tests/test_inventory_acceptance.py) | Pass |
| 2 | BR-01 | US-01-06 | Separate interest from returned principal | [TC-01-06](../../tests/test_inventory_acceptance.py) | Pass |
| 2 | BR-01 | US-01-07 | Track my chit contributions, payout and remaining instalments | [TC-01-07](../../tests/test_inventory_acceptance.py) | Pass |
| 5 | BR-02 | US-02-01 | See net worth and monthly cash flow | [TC-02-01](../../tests/test_dashboard_acceptance.py) | Pass |
| 5 | BR-02 | US-02-02 | Understand the next gap | [TC-02-02](../../tests/test_dashboard_acceptance.py) | Pass |
| 7 | BR-02 | US-02-03 | Switch between my individual dashboard and an authorized family dashboard | [TC-02-03](../../tests/test_family_dashboard_acceptance.py) | Pass |
| 7 | BR-02 | US-02-04 | See shared bills and funding gaps on the Family Dashboard | [TC-02-04](../../tests/test_family_dashboard_acceptance.py) | Pass |
| 7 | BR-02 | US-02-05 | Keep private items in my Individual Dashboard | [TC-02-05](../../tests/test_family_dashboard_acceptance.py) | Pass |
| 5 | BR-02 | US-02-06 | Compare historical and current financial charts | [TC-02-06](../../tests/test_dashboard_acceptance.py) | Pass |
| 5 | BR-02 | US-02-07 | See projected funding gaps as a chart | [TC-02-07](../../tests/test_dashboard_acceptance.py) | Pass |
| 7 | BR-02 | US-02-08 | Keep family chart data within current sharing permissions | [TC-02-08](../../tests/test_family_dashboard_acceptance.py) | Pass |
| 5 | BR-02 | US-02-09 | Review all my investments | [TC-02-09](../../tests/test_dashboard_acceptance.py) | Pass |
| 5 | BR-02 | US-02-10 | Review all my liabilities | [TC-02-10](../../tests/test_dashboard_acceptance.py) | Pass |
| 3 | BR-03 | US-03-01 | Allocate income by date | [TC-03-01](../../tests/test_calendar_acceptance.py) | Pass |
| 3 | BR-03 | US-03-02 | Prevent competing allocations from overspending | [TC-03-02](../../tests/test_calendar_acceptance.py) | Pass |
| 3 | BR-03 | US-03-03 | Account for late or uncertain bonuses | [TC-03-03](../../tests/test_calendar_acceptance.py) | Pass |
| 6 | BR-03 | US-03-04 | Pledge family funds without revealing the source | [TC-03-04](../../tests/test_family_planning_acceptance.py) | Pass |
| 3 | BR-04 | US-04-01 | Track recurring events and reminders | [TC-04-01](../../tests/test_calendar_acceptance.py) | Pass |
| 3 | BR-04 | US-04-02 | Track partial and overdue payments | [TC-04-02](../../tests/test_calendar_acceptance.py) | Pass |
| 4 | BR-08 | US-08-01 | Start with a partial forecast | [TC-08-01](../../tests/test_forecast_acceptance.py) | Pass |
| 4 | BR-08 | US-08-02 | Reconcile balances and cash movements | [TC-08-02](../../tests/test_forecast_acceptance.py) | Pass |
| 4 | BR-08 | US-08-03 | Compare near-term and full forecast | [TC-08-03](../../tests/test_forecast_acceptance.py) | Pass |
| 4 | BR-08 | US-08-04 | Forecast the remaining portion of an expected receipt | [TC-08-04](../../tests/test_forecast_acceptance.py) | Pass |
| 4 | BR-08 | US-08-05 | Forecast using the rules in force for each period | [TC-08-05](../../tests/test_forecast_acceptance.py) | Pass |
| 4 | BR-08 | US-08-06 | See when an applicable rule is missing | [TC-08-06](../../tests/test_forecast_acceptance.py) | Pass |
| 4 | BR-08 | US-08-07 | Forecast loan rates from the correct reset date | [TC-08-07](../../tests/test_forecast_acceptance.py) | Pass |
| 4 | BR-08 | US-08-08 | See how a lender revision changes upcoming payments | [TC-08-08](../../tests/test_forecast_acceptance.py) | Pass |
| 6 | BR-09 | US-09-01 | Plan a shared bill | [TC-09-01](../../tests/test_family_planning_acceptance.py) | Pass |
| 1 | BR-09 | US-09-02 | Manage invitations and membership | [TC-09-02](../../tests/test_family_acceptance.py) | Pass |
| 2 | BR-10 | US-10-01 | Control visibility per item | [TC-10-01](../../tests/test_inventory_acceptance.py) | Pass |
| 7 | BR-10 | US-10-02 | Revoke sharing across family outputs | [TC-10-02](../../tests/test_family_dashboard_acceptance.py) | Pass |
| 6 | BR-11 | US-11-01 | Count joint balances once | [TC-11-01](../../tests/test_family_planning_acceptance.py) | Pass |
| 6 | BR-11 | US-11-02 | Audit authorized shared changes | [TC-11-02](../../tests/test_family_planning_acceptance.py) | Pass |
| 1 | BR-12 | US-12-01 | Sign in and isolate records | [TC-12-01](../../tests/test_family_acceptance.py) | Pass |
| 7 | BR-12 | US-12-02 | Recheck export permissions after request | [TC-12-02](../../tests/test_family_dashboard_acceptance.py) | Pass |
| 7 | BR-12 | US-12-03 | Handle account deletion | [TC-12-03](../../tests/test_local_retention_acceptance.py) | Pass locally, hosted blocked |
| 7 | BR-12 | US-12-04 | Run the local POC without paid or hosted services | [TC-12-04](../../tests/test_family_dashboard_acceptance.py) | Pass |
| 1 | BR-12 | US-12-05 | Accept invitations only on the intended local account | [TC-12-05](../../tests/test_family_acceptance.py) | Pass |

## Findings and release conditions

- **Fixed** — Signing out in a different React tab left Account visible. Session change notifications now clear the other tab without transmitting credentials. The regression uses two tabs in one Chromium context. This check covers browsers supporting BroadcastChannel. Server-side session expiry and logout through Swagger rely on the next authenticated request.
- **Fixed** — The former M0 reference mixed OpenAPI versions, omitted response shapes and misrepresented validation errors, CSRF requirements and nullable rate types. The [schema adapter](../../backend/app/api_docs.py) documents the M1 wire format for the local Swagger bundle. Health executed with external requests blocked. A successful response for an operation does not establish every error path or nested field.
- **Review before approval** — Confirm the personal-only report preview, desktop sidebar, mobile navigation and scoped family views. Browser report printing and CSV operate on loaded data. Fresh authorization at download is limited to server-managed account exports. Moderated usability, screen-reader testing and other browser engines remain unverified.
- **Hosted release blocked** — US-12-03 requires the [retention, restore and deletion gate](m1-signoff.md#hosted-account-deletion-release-gate). Successful container checks cover the local test configuration only.

## Decision log

| Reviewer | Decision | Date and reviewed commit | Exceptions or follow-up |
| --- | --- | --- | --- |
| Product owner | Pending — approve local scope, request changes or reject | Pending | Record walkthrough results against the seven slices |
| Hosted release owner | Blocked | Pending | US-12-03 |

Before signing, identify the reviewed commit, record any failed steps and link the retest. Repeat the [feature gate](../05-test/README.md), backend pytest, frontend build, unit and Chromium suites and [response audit](../04-develop/m1-api.md#repeat-the-contract-audit) after changes.
