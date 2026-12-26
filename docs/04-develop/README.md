# Development handoff

**[M3 P3 local evaluation](m3-p3.md)** builds on [P2](m3-p2.md) and [P1](m3-p1.md). Migrate to Alembic revision `0024` before starting the updated backend. See [AI settings, hosted approval and API contracts](m3-p0.md). [M2 implementation plan](m2-implementation-plan.md) and [document workflows](m2-api.md).

Open **Documents → Import a salary slip** to [review payroll entries](m2-api.md#payslip-review).

Open **Forecast → What if? Compare six months** to pause a scheduled income or add a monthly expense. [Scenario inputs and expected results](m2-api.md#personal-what-if-comparison).

Use **Account and data → AI models and privacy** to try the [offline summary profiles](m2-api.md#offline-model-profiles).

Open **Documents → select a file → Ask about this file** for [offline answers with page references](m2-api.md#offline-document-questions).

Use the [M1 implementation plan](m1-implementation-plan.md) for the build order and acceptance gates.
See the [Individual Dashboard guide](m1-individual-dashboard.md) for the Overview, Investments and Liabilities views.
See the [family planning guide](m1-family-planning.md) for canonical joint records, ownership, bill funding and membership departure.
See the [Family Dashboard and account controls guide](m1-family-dashboard.md) for scope, history consent, exports and the pending deletion policy.
Use the [focused cash-flow setup guide](m1-cash-flow-setup.md) for suggested actions in My money.
See [M1 validation](../05-test/m1-validation.md) for implemented behavior, data regressions and calendar performance.
Open **Forecast** for the personal 30- and 90-day projections. Use the [baseline forecast guide](m1-baseline-forecast.md) for opening balances, calculation previews and lender revisions.

See the [M0 implementation and handoff plan](m0-implementation-plan.md) for code locations and verification. The [sign-off](../06-deliver/m0-signoff.md) records the accepted revision.

The [design baseline](../03-design/README.md) is frozen. M0 development uses `phase-0-foundation` and the [six M0 work items](../02-plan/README.md#m0-application-foundation) to guide development.

- Set up separate `frontend/` and `backend/` folders. Keep business rules, calculations and authorization in the backend, with versioned migrations in `backend/alembic/`.
- Use synthetic accounts and data. Verify the installed application runs offline.
- Follow the [test design](../05-test/TDD.md) and [CI/CD plan](../06-deliver/ci-cd-devops.md). Record work item IDs, pull requests, test results and migration evidence in the [Codex Evidence Pack](../CODEX-EVIDENCE-PACK.md).
- M1 completed on `phase-1-personal-family-planning` for the local POC. This approved baseline is integrated into `phase-2-intelligence`.

## Running the M0 foundation

Install Python 3.12, uv, and Node.js 24. From the repository root, install locked dependencies and build the frontend.

```sh
(cd backend && uv sync --locked)
(cd frontend && npm ci && npm run build)
```

**First run.** From the repository root, create the SQLite database and its parent directory before provisioning a synthetic account. Enter a synthetic passphrase of 12–256 characters when prompted. The default database is `backend/local/finlife.sqlite`. If you set `FINLIFE_DB`, use the same path for every command.

```sh
(cd backend && uv run --offline --no-sync python -m app migrate)
(cd backend && uv run --offline --no-sync python -m app provision demo)
```

**Start or restart.** Run this from the repository root and sign in as `demo` at http://127.0.0.1:8765. The service runs migrations on startup and reuses the existing account.

```sh
(cd backend && uv run --offline --no-sync python -m app serve)
```

## Try M1 family membership locally

Use the existing setup to provision two distinct synthetic accounts. Sign into each in a separate browser profile or private window. Create a family in the **Families** section, choose it, and invite the second account by local username. On the second account, refresh families and accept the invitation. Invitations expire after seven days. Resending replaces an active invitation.

Transfer administration from the member list before the creator leaves. Membership controls family access. Each account keeps its own synthetic sample private. Use `backend/.venv/bin/python scripts/validate_features.py` from the repository root to run the three registered API acceptance cases.

## Try M1 financial inventory locally

Sign in with a synthetic account and open **My money**. Add an item, select it from the list, and use **Dated valuations** to record an amount and observation date. Leave the amount blank for an unknown value. A linked item can represent a relationship such as a property and its loan. Archiving keeps prior valuations and cash activity and revokes existing grants.

Add a cash event under the selected item. Open its dated entry in **Cash calendar** to edit the expected event or record a receipt or payment. Enter payout income and principal together when the split is known. The single-bill preview compares the unpaid amount with one eligible receipt by the due date. It does not reserve that receipt. See the [calendar walkthrough](#try-m1-calendar-and-income-allocation) to save income assignments or generate recurring events.

To share an item, join a family, select it under **Shared items**, then open **Preview sharing selected item** and confirm the disclosure. The preview contains the label, category, latest value and its date. Notes, related records and cash activity stay private. A second signed-in family member can see the disclosed fields in **Shared items**. Refresh that view after the owner stops sharing to verify removal.

## Try M1 calendar and income allocation

Open **My money**, select a synthetic item and choose **Add recurring commitment**. Enter the next due date and choose weekly, monthly or yearly. The app generates occurrences through 90 days ahead on refresh. A schedule anchored to the 31st uses the last day in short months and returns to the 31st when available. Closing a commitment cancels unpaid occurrences after today and keeps previous dates and payments. **Show cancelled events** includes cancelled occurrences in the calendar.

Use **Reminders** for obligations due within seven days or overdue. Dismissal affects the reminder for that due date only. Record partial payments in the occurrence, where the remaining amount stays visible until paid, rescheduled or cancelled.

For income, enter an expected cash event and set its certainty. Open a bill in **Cash calendar**, expand **Assign income**, and save one or more requests. Lower priority numbers are funded first. At equal priority, the earlier due date wins, with a stable record order for ties. Confirmed income dated on or before the bill can cover it. Estimated income, unknown dates, missed expected deposits and late receipts do not count toward confirmed coverage. For a combined FD or chit payout, only recorded interest or income can be assigned. Enter expected FD interest as a passive-income occurrence when tracking it separately from principal.

Assignment changes update the unassigned amount across bills and do not post a receipt or payment. The figures measure assigned funding. Whole-account liquidity forecasting is covered in the next slice.

## Test locations and commands

Run these commands from the repository root. Install Playwright Chromium once with `(cd frontend && npx playwright install chromium)`, or set `FINLIFE_CHROMIUM` to an installed Chromium executable.

| Area | Cases | Command |
| --- | --- | --- |
| API, security and migration | `backend/tests/` | `(cd backend && uv run --offline --no-sync python -m pytest -q)` |
| Frontend component | `frontend/tests/screen.test.tsx` | `(cd frontend && npm test)` |
| Frontend type checks and bundle | `frontend/src/` | `(cd frontend && npm run build)` |
| Local browser | `frontend/tests/foundation.spec.ts` | `(cd frontend && npm run test:browser)` |

Stop the local service before the browser tests or start it with `serve --port 8766`. Playwright needs port 8765 for its own FastAPI server with a temporary SQLite database. The smoke test rejects external page requests. On M1, the migration suite upgrades a foundation database from `0001` a family database from `0002`, an inventory database from `0003`, and a calendar database from `0004`. M0 remains a local synthetic-data foundation.

For an authenticated HTTPS preview behind a proxy, set `FINLIFE_PREVIEW_ORIGIN` to the exact external HTTPS origin with no trailing slash. Preview sign-in requires that origin and issues a Secure session cookie.

## Running M0 with Docker Compose

From the repository root, build the separate Nginx and Python images, start both services, and provision a synthetic test account.

```sh
docker compose up --build -d --wait
docker compose exec backend /app/.venv/bin/python -m app provision demo
```

Open http://127.0.0.1:8700 and sign in with the synthetic passphrase you entered. Set `FINLIFE_PORT` to change the host port. Nginx serves the compiled React frontend and forwards `/api/` to the private backend service. The backend runs migrations on startup and persists SQLite in the Compose volume. `docker compose down` stops both services and retains the volume. This configuration is for local M0 validation with synthetic data.

## Development API documentation

Open **Swagger UI** at `/api/docs` on the running service. In the default local setup, use http://127.0.0.1:8765/api/docs. With Docker Compose, use http://127.0.0.1:8700/api/docs. The generated OpenAPI schema is at `/api/openapi.json`. Swagger assets are bundled locally and work without a CDN.

Use **Try it out** to call the health endpoint. For protected endpoints, sign in with a synthetic account in the same browser. Successful sign-in stores an HttpOnly session cookie. The sign-out operation requires the session’s `csrf_token` from `GET /api/v1/me` in the `X-CSRF-Token` header.

See the [M1 API guide](m1-api.md) for authenticated writes, the operation inventory, error handling and contract verification.
