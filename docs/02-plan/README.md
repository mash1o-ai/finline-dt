# FinLife delivery plan

**Next milestone** · [M4 business and self-employed financial management](m4-user-stories.md) is planned with three P0, three P1 and two P2 features. Dates are open.

**M3** · [Four P0 stories](../04-develop/m3-p0.md) implemented locally on `phase-3-financial-guidance`. [Ten P1 stories](../04-develop/m3-p1.md) implemented. [P2](../04-develop/m3-p2.md) covers ranks 15–30. [P3](../04-develop/m3-p3.md) covers ranks 31–38 for local evaluation. M0–M2 tracker totals remain unchanged.

**M2 handoff** — `phase-2-intelligence` now includes the accepted M1 closure `f8f7959`. Use the [seven-slice plan](../04-develop/m2-implementation-plan.md), [M2 user stories](m2-user-stories.md) and [24 story tests](../05-test/TDD.md#m2-story-acceptance-matrix). Previous target dates remain estimates.

The design is frozen. [M0 was signed off](../06-deliver/m0-signoff.md) on 16 December 2026. The user approved [BRD v0.6](../01-requirements-gathering/BRD.md) as the frozen planning baseline. The BR-16 addendum brings the plan to 16 features and 66 product stories. Six foundation tasks bring the total to **72 planned work items**.

Record the approved scope baseline, prioritized backlog, estimates, available capacity, owners, dependencies, milestones and risks here. Map backlog items to BRD IDs and identify the first-release scope that fits within the one-month timebox.

Advance once the delivery scope, owners and milestones are agreed and deferred work is recorded.

## Planning work

Review the [pending product, schedule and design decisions](approval-review.md) before revising milestone dates or changing scope.

Use the [frozen high-level design](../03-design/HLD.md) to estimate the offline POC and evaluate upgrade paths before agreeing the release scope.

1. Account for effort spent and remaining work on [M0 Application foundation](#m0-application-foundation) first. Then prioritize the [individual and family acceptance flows](../01-requirements-gathering/requirements-review.md#end-to-end-acceptance-flows) and estimate them against the remaining capacity.
2. Decide the minimum M1 release scope and which M2 work fits. Review elapsed story dates and dependencies before revising the milestones. Keep 1 January 2027 as the current target while feasibility is assessed.
3. Assign owners and decision dates for forecast defaults, family ownership and privacy, offline account recovery, and optional provider access. Use the [requirements review](../01-requirements-gathering/requirements-review.md#findings-and-decisions-before-approval) as the starting list.
4. Log proposed changes with the affected BR IDs, rationale, schedule and test impact, and approval. Apply approved changes to a new baseline revision and update the tracker.

## Branch milestones and completion tracker

**M0 → M1 → M2** is the delivery order. The [design baseline](../03-design/README.md) is frozen. Keep 1 January 2027 as the delivery target pending capacity review and final regression. The December dates in the story tracker are earlier estimates.

| Ordered milestone | Branch | Planned scope | Acceptance and handoff |
| --- | --- | --- | --- |
| M0 · Application foundation | `phase-0-foundation` | 6 tasks, M0-01 through M0-06 | Demonstrate offline startup, two isolated accounts, database migration and restore, safe diagnostics and passing build and smoke checks. Record acceptance and integrate the accepted commit into M1. |
| M1 · Personal finance and family planning | `phase-1-personal-family-planning` | 42 stories across BR-01–04 and BR-08–12 | **Complete locally** at `1833a63`. [UI acceptance and limits](../06-deliver/m1-ui-approval.md). |
| M2 · Imports, simulations, assistant and support | `phase-2-intelligence` | 24 stories across BR-05–07 and BR-13–16 | Start after M1 acceptance and integration. Rerun earlier checks and verify import review, isolated simulations, authorized citations, model consent, quote freshness and ticket privacy. Submit regression results and rollback evidence for the release decision. |

Record the accepted commit, test results, scope decisions and unresolved issues in the [Evidence Pack](../CODEX-EVIDENCE-PACK.md) at each handoff. Use reviewed pull requests with passing validation and keep `main` as the release branch.

The [completion tracker](completion-tracker.csv) has one row per user story. Feature IDs group the subtasks, and each story has a test ID, test level, steps, expected result, deadline and status. Record the automation selector and completion evidence on the same row. A feature is complete when all its stories are complete and the required checks pass.

## Linear project plan

The [FinLife project](https://linear.app/m-codex/project/finlife-ee0d08dfaff5) uses five milestones. See the [verified Linear issue map](linear-status.md) for all 118 work items. Linear calls M1 “Personal finance and family planning”. [M0-06](https://linear.app/m-codex/issue/M-7/m0-06-tooling-and-handoff) is the completed prerequisite for all 42 M1 issues. Integration and product approval are separate steps.

The [completion tracker](completion-tracker.csv) is authoritative for M1 and M2. The M0 table below supplies foundation scope and [M0 progress](m0-progress.csv) supplies status and evidence. The M3 and M4 story documents below extend this baseline. The [Linear issue CSV](linear-issues.csv) is generated from both sources for M0–M2 only. Edit the sources and run `python3 scripts/export_linear_issues.py` to regenerate it. Feature validation rejects a stale export. The export carries the story and test IDs, branch, test steps, expected result and mapped status. Existing estimates and due dates are managed in the plan or Linear and are excluded from the import snapshot.

1. Match existing issues by the M0 task ID or US story ID at the start of each title. Preserve existing issue history, owners and progress. Import only missing rows using the [Linear CSV importer](https://github.com/linear/linear/tree/master/packages/import#linear-csv).
2. Assign issues with the `FinLife M0`, `FinLife M1` and `FinLife M2` labels to the corresponding project milestones. Labels support filtering. Project assignment, milestone order and blocking relationships require separate configuration in Linear.
3. Use M0-06 as the foundation handoff after M0-01 through M0-05. Keep M1 work queued until that handoff is accepted and M2 queued until the M1 handoff is accepted. Check for 6, 42 and 24 unique items respectively.
4. Within M1 start with accounts and item privacy, then inventory, calendar, allocations and forecast. Complete joint records before family planning and both dashboard views. Within M2 verified imports and model settings precede document analysis. Complete simulations and document analysis before advisor comparisons. Pricing and support can proceed independently after M1. See the [feature dependencies](../01-requirements-gathering/features/README.md).

## M0 Application foundation

The [accepted M0 baseline](../06-deliver/m0-signoff.md) is `199ebd6` on `phase-0-foundation`. M0 establishes a runnable base with synthetic data. Full product workflows and their existing BRD acceptance cases belong to M1 and M2. Use the [Foundation LLD](../03-design/foundation-lld.md) and [security design](../03-design/security-design.md) as design inputs.

| Work item | Planned deliverable | Evidence to accept |
| --- | --- | --- |
| M0-01 Frontend | React, TypeScript and Vite scaffold with navigation, a sign-in screen and a protected placeholder page. Bundle the assets locally. | The frontend builds and opens offline after setup. An unauthenticated user cannot open the protected page. |
| M0-02 Backend | FastAPI scaffold, versioned API, health endpoint, OpenAPI contract and standard error response. Serve the built UI and API from the same local origin. | A smoke check starts the service, calls the health endpoint and verifies a protected API response from the frontend. |
| M0-03 Database | Local SQLite through SQLAlchemy, with Alembic migrations, foreign keys and synthetic accounts. Follow the [database design](../03-design/database-design.md) for migration history and portability. | A fresh database migrates successfully, an older fixture upgrades once a prior revision exists, and a restored fixture preserves account identity and constraints. |
| M0-04 Security | Local sign-in, password hashing, expiring and revocable sessions, request forgery protection and a server-side ownership check. Keep the service bound to loopback by default. | Two synthetic accounts can sign in and sign out. Tests deny cross-account access and reuse of a revoked session. |
| M0-05 Diagnostics | Structured local logs with request IDs, sanitized API errors and a minimal diagnostic view for the signed-in user. | A synthetic failure has a matching request ID across UI and logs, with credentials and financial values excluded. |
| M0-06 Tooling and handoff | Reproducible setup commands, pinned dependencies, frontend build and lint, backend tests, and a browser smoke test integrated with repository validation. See the [CI/CD plan](../06-deliver/ci-cd-devops.md#continuous-integration). | A clean checkout runs after setup without network access or provider credentials. Record validation results, commit and CI evidence in the Evidence Pack. |

**Gate to M1** — The [Evidence Pack](../CODEX-EVIDENCE-PACK.md#m0-handoff-review) records the M0 decision and accepted commit. The project owner authorized M1 kickoff on 16 December 2026. The M1 branch includes the signed-off baseline.

## Current milestone progress

**M1 complete for local use · 22 December 2026.** All 42 local cases passed. The tracker retains 41 Complete rows and US-12-03 Blocked for the unapproved hosted scope. As of 24 December, all 24 M2 stories are in progress with local pilots. M2 release sign-off remains open.

| Milestone | Product features | Planned items | Progress |
| --- | --- | --- | --- |
| M0 Application foundation | — | 6 tasks | All six tasks complete. Offline verification and both GitHub workflows passed. [Signed off](../06-deliver/m0-signoff.md) for local use. |
| M1 Foundation and family planning | 9 | 42 | All seven local slices passed acceptance. See the [M1 sign-off](../06-deliver/m1-signoff.md) and [hosted deletion release gate](../06-deliver/m1-signoff.md#hosted-account-deletion-release-gate). |
| M2 Imports, simulations, assistant and support | 7 | 24 | Includes the approved [BR-16 support ticket enhancement](../01-requirements-gathering/features/16-in-app-support.md). Confirm support ownership and response targets and re-estimate M2 capacity. |
| M3 Financial intelligence and personalization | 16 capabilities | 38 ranked stories | Local evaluation. Release review remains open. |
| [M4 Business and self-employed financial management](m4-user-stories.md) | 8 | 8 initial stories | Next milestone. P0 has three features, P1 has three and P2 has two. Scheduling pending. |

- **Planning baseline:** BRD v0.6 plus the BR-16 addendum and the [CSV tracker](completion-tracker.csv) cover 16 features and 66 planned cases.
- **Schedule:** M0 is now a prerequisite. The existing M1 and M2 CSV dates are prior estimates. Re-estimate milestones against M0 effort and remaining capacity before confirming the 1 January delivery target.
- **Validation gate:** The local hook and GitHub workflow were added earlier. The GitHub server-side required merge check remains unenforced because the ruleset request was denied.
