# Vercel deployment feasibility

**Decision pending.** Vercel is a feasible hosting candidate for FinLife. A static preview can demonstrate the UI with synthetic fixtures. An authenticated preview needs a hosted API and durable storage. The [M0 sign-off](m0-signoff.md) covers offline development, and the [local delivery plan](ci-cd-devops.md#offline-poc-delivery) remains the path for a zero-cost offline run.

## Deployment options

| Option | Fit | Work to validate |
| --- | --- | --- |
| Vercel static preview | Suitable for a frontend-only walkthrough with synthetic fixtures. The current UI calls the FastAPI session and data endpoints, so an authenticated walkthrough needs the next option or a separately hosted backend. | Build the Vite assets and verify deep links. Prepare fixtures for scenarios shown in the preview and label sample data. |
| Vercel frontend and FastAPI on Vercel Functions | Candidate for a hosted preview and, subject to the release checks below, a hosted release. | Build `frontend/` to `dist`. Give `backend/` a supported ASGI entry point and route `/api/*` to it from the frontend origin. Verify the function runtime, dependencies, routes and durable database. |
| Vercel frontend and a Python container on a separate host | Candidate if the backend needs a persistent process, container controls or separate workers. | Host the backend separately, verify same-origin API proxying, protect the backend origin and operate database connections, secrets and migrations on the selected host. |

Vercel documents Vite deployments, FastAPI on Python Functions and URL rewrites. FinLife's current Compose deployment uses two container images. A Vercel Functions deployment requires adapting that topology. [Vite](https://vercel.com/docs/frameworks/frontend/vite) · [FastAPI](https://vercel.com/docs/frameworks/backend/fastapi) · [Rewrites](https://vercel.com/docs/rewrites)

## Hosted work required

- **Routing.** Keep the browser's `/api/v1/*` calls on the same public origin. Test that API paths, status codes and cookie headers survive forwarding. Route frontend deep links to the app shell only after matching API paths. Verify the direct backend URL enforces equivalent access checks if reachable.
- **Persistence.** Use managed PostgreSQL or an equivalent durable database for hosted accounts, sessions and financial records. The current backend creates a SQLite file and uses SQLite-specific SQL and connection settings. Adapt those paths, review SQL dialect and transaction behavior, and validate connection limits and pooling for the chosen runtime. Run Alembic as a controlled deployment step before directing traffic to the new version. Verify fresh migrations, an upgrade and backup restoration. [Vercel storage options](https://vercel.com/docs/storage)
- **Security.** Use separate preview and production credentials and databases. Test the hosted HTTPS cookie and CSRF policy using the actual frontend origin, including refresh, expiry and sign-out across function instances. Enforce item permissions at the API and keep authenticated responses out of shared caches. Verify logs and traces omit private paths, query values and credentials. Treat preview access controls as an additional layer.
- **Operations and cost.** Check platform and database plan eligibility, regions, connection capacity, function duration, memory, payload and deployment size. Estimate spend separately for Vercel and the database, and confirm plan terms before relying on a free tier. Test backup recovery and app rollback against the migrated database. Assess M2 jobs such as document extraction and scheduled quote refresh separately. [Function limits](https://vercel.com/docs/functions/limitations) · [Plans and pricing](https://vercel.com/pricing)

## Feasibility check for a hosted preview

1. Use a protected deployment with synthetic data and a dedicated preview database. Prove that a frontend deep link loads and that API routes return the expected status and response type.
2. Use two isolated browser sessions. Verify sign-in, refresh, sign-out, owner-only reads and, once the M1 flows exist, family sharing and revocation. Redeploy and confirm that saved data persists and revoked credentials remain unusable.
3. Apply a migration and rehearse a compatible rollback or a tested recovery with the preview data. Record the exact commit, deployment, schema revision, measured limits and cost assumptions in the [Evidence Pack](../CODEX-EVIDENCE-PACK.md).

A public release would follow the [hosted promotion and rollback process](ci-cd-devops.md#hosted-delivery-and-rollback) and the [public security checks](../03-design/security-design.md#public-launch-checks). This assessment uses the existing code and vendor documentation. Deployment and runtime feasibility still require the preview checks above.

## Protected full-app preview

The [Vercel project](https://vercel.com/maheshc276-8903/finline-dt) was created with deployment protection enabled. The repository's Vercel Services configuration routes the React frontend and FastAPI backend under one origin. Vercel Services is in beta. The supported preview data is synthetic. Hosted account deletion and hosted backup/restore policy remain pending under US-12-03.

1. In the existing Vercel project, add a dedicated Neon PostgreSQL database through Marketplace. Enable its TLS connection URL as the server-only `DATABASE_URL` variable for Preview. Check the project's plan and the database plan before accepting any charge. Preserve Vercel Authentication on the preview.
2. From `backend/` in a trusted admin environment with the dedicated database URL set, run `uv sync --locked --extra hosted`, then `uv run --offline --no-sync python -m app migrate-hosted`. Use `uv run --offline --no-sync python -m app provision-hosted demo` to create a synthetic account with a private passphrase. Keep the database URL and passphrase out of source control and build logs. Application requests do not run migrations.
3. Deploy the tested revision to a protected Preview. Verify that the same HTTPS origin serves the React application and `/api/v1/health`. Sign in, record a synthetic balance, verify the forecast, then sign in again after a second deployment to confirm the database keeps records. Verify member access and sign-out.
4. Keep local and hosted backup operations in their respective environments. The SQLite retention commands are for the local POC. A rollout using real financial records needs the approved hosted retention and restore policy.

The FastAPI service requires PostgreSQL at startup and uses secure same-origin session cookies. PostgreSQL API writes preserve the existing serialized validation boundary with a transaction lock, while reports use repeatable-read snapshots. This favors correct pacing for the initial preview. Database load and availability should be measured before opening access beyond the protected preview.
