# M0 implementation and handoff

The foundation runs on `phase-0-foundation`. The tested implementation is commit [84169a4](https://github.com/mash1o-ai/finline-dt/commit/84169a4). Scope is limited to synthetic accounts, session controls, a protected sample and diagnostics. See the [M0 progress tracker](../02-plan/m0-progress.csv) and [setup and test commands](README.md).

| Work item | Implementation | Verification |
| --- | --- | --- |
| M0-01 Frontend | Build React and TypeScript with Vite. Verify the session before displaying the protected view. Keep frontend tests in `frontend/tests/`. | Build the assets. Exercise sign-in, sample record, diagnostics and sign-out in Chromium while blocking external page requests. |
| M0-02 Backend | Serve health, OpenAPI and protected routes through FastAPI under `/api/v1`. Use Nginx to proxy the same origin in Compose. | Verify health, session lookup and owner-only access through the backend suite and container smoke. |
| M0-03 Database | Keep account, session and throttle schema in `backend/alembic/versions/0001_foundation.py`. Run migrations before serving and persist the Compose SQLite volume. | Migrate an empty database and restore a backup. Rerun the Compose smoke after restarting the backend. Add a prior-schema fixture when another revision exists. |
| M0-04 Security | Hash passphrases with Argon2, throttle login and enforce expiry, revocation and ownership server-side. Protect logout with a CSRF token. Configure the preview origin explicitly and use a Secure partitioned cookie for the embedded preview. | Test account isolation and expired and revoked sessions. Compare preview diagnostics with actual sign-in and sign-out requests. |
| M0-05 Diagnostics | Correlate sanitized responses and local logs with request IDs. Scope recent activity to the signed-in account. | Exercise the access denial and scoped activity tests and match the demo’s request IDs to logs. |
| M0-06 Tooling and handoff | Install from the uv and npm locks. Build the Python backend and Nginx frontend separately. Add backend, frontend, Chromium and Compose smoke checks to GitHub Actions. | Local checks passed. Review the GitHub workflow for the milestone candidate and record the acceptance decision. |

## Handoff order

1. Review CI results and any failures against the candidate commit. Record the run and outcome in the Evidence Pack.
2. Record the M0 acceptance decision and accepted commit. Mark M0-06 complete when the handoff is accepted.
3. Integrate the accepted foundation into `phase-1-foundation`. Start M1 product work after approval. Integrate the accepted M1 baseline before M2.

The [product tracker](../02-plan/completion-tracker.csv) retains the 66 M1 and M2 stories. The [Linear export](../02-plan/linear-issues.csv) is generated from the product tracker, M0 scope and M0 progress.
