# Plan

**Status:** Active since 13 December 2026. The user approved [BRD v0.6](../01-requirements-gathering/BRD.md) as the frozen planning baseline. The baseline includes 15 features and 63 planned acceptance cases.

Record the approved scope baseline, prioritized backlog, estimates, available capacity, owners, dependencies, milestones and risks here. Map backlog items to BRD IDs and identify the first-release scope that fits within the one-month timebox.

Advance once the delivery scope, owners and milestones are agreed and deferred work is recorded.

## Planning work

Review the [pending product, schedule and design decisions](approval-review.md) before revising milestone dates or changing scope.

Use the [proposed high-level design](../03-design/HLD.md) to estimate the offline POC and evaluate upgrade paths before agreeing the release scope.

1. Estimate [M0 Application foundation](#m0-application-foundation) first. Then prioritize the [individual and family acceptance flows](../01-requirements-gathering/requirements-review.md#end-to-end-acceptance-flows) and estimate them against the remaining capacity.
2. Decide the minimum M1 release scope and which M2 work fits. Review elapsed story dates and dependencies before revising the milestones. Keep 1 January 2027 as the current target while feasibility is assessed.
3. Assign owners and decision dates for forecast defaults, family ownership and privacy, offline account recovery, and optional provider access. Use the [requirements review](../01-requirements-gathering/requirements-review.md#findings-and-decisions-before-approval) as the starting list.
4. Log proposed changes with the affected BR IDs, rationale, schedule and test impact, and approval. Apply approved changes to a new baseline revision and update the tracker.

## Branch milestones and completion tracker

| Milestone | Branch | Window | Feature scope |
| --- | --- | --- | --- |
| M0 Application foundation | `phase-0-foundation` (proposed) | After design and implementation approval, before M1 | Runnable offline baseline covering frontend, backend, security, database, testing and diagnostics |
| M1 Foundation and family planning | `phase-1-foundation` | After M0 acceptance. Previous 4–20 December window to be re-estimated. | BR-01 through BR-04 and BR-08 through BR-12 |
| M2 Imports, simulations, assistant and support | `phase-2-intelligence` | After M1. Previous 21–30 December window to be re-estimated. | BR-05 through BR-07 and BR-13 through BR-16 |

Keep 1 January 2027 as the delivery target pending a capacity review that includes M0 and time for final regression. Rebaseline M1 and M2 dates together during planning. Implementation requires explicit approval.

The [completion tracker](completion-tracker.csv) has one row per user story. Feature IDs group the subtasks, and each story has a test ID, test level, steps, expected result, deadline and status. Record the automation selector and completion evidence on the same row. A feature is complete when all its stories are complete and the required checks pass.

Start feature work only after M0 acceptance and integration into the M1 branch. Integrate M1 into M2 before work that depends on M1. Use small commits, update the Evidence Pack with each substantive change, and integrate via a pull request with passing validation. Keep `main` as the release branch.

## M0 Application foundation

**Status:** Planned. No branch or implementation work has started. M0 establishes a runnable base with synthetic data. Full product workflows and their existing BRD acceptance cases belong to M1 and M2. Use the [Foundation LLD](../03-design/foundation-lld.md) and [security design](../03-design/security-design.md) as design inputs.

| Work item | Planned deliverable | Evidence to accept |
| --- | --- | --- |
| M0-01 Frontend | React, TypeScript and Vite scaffold with navigation, a sign-in screen and a protected placeholder page. Bundle the assets locally. | The frontend builds and opens offline after setup. An unauthenticated user cannot open the protected page. |
| M0-02 Backend | FastAPI scaffold, versioned API, health endpoint, OpenAPI contract and standard error response. Serve the built UI and API from the same local origin. | A smoke check starts the service, calls the health endpoint and verifies a protected API response from the frontend. |
| M0-03 Database | Local SQLite through SQLAlchemy, with Alembic migrations, foreign keys and synthetic accounts. Follow the [database design](../03-design/database-design.md) for migration history and portability. | A fresh database migrates successfully, an older fixture upgrades once a prior revision exists, and a restored fixture preserves account identity and constraints. |
| M0-04 Security | Local sign-in, password hashing, expiring and revocable sessions, request forgery protection and a server-side ownership check. Keep the service bound to loopback by default. | Two synthetic accounts can sign in and sign out. Tests deny cross-account access and reuse of a revoked session. |
| M0-05 Diagnostics | Structured local logs with request IDs, sanitized API errors and a minimal diagnostic view for the signed-in user. | A synthetic failure has a matching request ID across UI and logs, with credentials and financial values excluded. |
| M0-06 Tooling and handoff | Reproducible setup commands, pinned dependencies, frontend build and lint, backend tests, and a browser smoke test integrated with repository validation. See the [CI/CD plan](../06-deliver/ci-cd-devops.md#continuous-integration). | A clean checkout runs after setup without network access or provider credentials. Record validation results, commit and CI evidence in the Evidence Pack. |

**Gate to M1:** Review the agreed design and obtain explicit approval before starting M0. Once M0 checks pass, record the accepted commit and evidence, integrate that baseline into the M1 branch, and confirm approval to begin feature development. M0 work is tracked above. The existing story CSV continues to track the frozen product requirements.

## Progress as of 13 December 2026

**Active stage:** 02 Plan. The frozen requirements and BR-16 addendum have 66 planned stories and acceptance cases. Application implementation and executable product tests have zero completed stories.

| Milestone | Features | Planned stories | Progress |
| --- | --- | --- | --- |
| M1 Foundation and family planning | 9 | 42 | Requirements cover the offline POC, local accounts and family access, inventory, dashboards, forecasts and effective-dated calculations. Fourteen story target dates have passed while scope approval is pending. |
| M2 Imports, simulations, assistant and support | 7 | 24 | Includes the approved [BR-16 support ticket enhancement](../01-requirements-gathering/features/16-in-app-support.md). Confirm support ownership and response targets and re-estimate M2 capacity. |

- **Published baseline:** GitHub commit `e70f460` contains BRD v0.4 with 12 features and 52 cases. GitHub Actions passed for that commit.
- **Planning baseline:** BRD v0.6 plus the BR-16 addendum and the [CSV tracker](completion-tracker.csv) cover 16 features and 66 planned cases.
- **Schedule:** M0 is now a prerequisite. The existing M1 and M2 CSV dates are prior estimates. Re-estimate milestones against M0 effort and remaining capacity before confirming the 1 January delivery target.
- **Validation gate:** The local hook and GitHub workflow were added earlier. The GitHub server-side required merge check remains unenforced because the ruleset request was denied.
