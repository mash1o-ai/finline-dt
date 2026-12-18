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

## Selected demo deployment with persistent SQLite

The approved demo topology is a protected Vercel frontend plus the FastAPI container on a separate HTTPS host. The backend needs one writable persistent volume. Use synthetic accounts and records.

| Component | Configuration |
| --- | --- |
| Vercel project | Use branch `deploy/vercel-sqlite-demo`, root `frontend/`, and deployment protection. The gateway sends `/api/*` to the configured backend. Set Preview-only server variables `FINLIFE_BACKEND_ORIGIN` and `FINLIFE_GATEWAY_SECRET`. |
| FastAPI host | Deploy from the same revision using `backend/Dockerfile`. Run one backend replica and mount a persistent volume at `/data` writable by UID 10001. Expose internal port 8000 through HTTPS with `/api/v1/health` as the health check. Set `FINLIFE_DB=/data/finlife.sqlite`, `FINLIFE_PREVIEW_ORIGIN` to the exact protected frontend origin, and the matching `FINLIFE_GATEWAY_SECRET`. |

Generate a dedicated random gateway secret and set it using each provider's secret manager. Browser requests use relative API paths. The gateway only forwards the FinLife session cookie, required request headers and the requested API path. The backend requires the shared gateway secret for data requests and checks the configured HTTPS origin on mutations. Deploy the preview with Vercel Authentication enabled.

The container applies migrations at startup. Use the backend host's console to run `/app/.venv/bin/python -m app provision demo` against the mounted database and enter a synthetic account passphrase. Use the same volume on restarts and redeployments. Do not mount the local development database into this service.

After deploying a protected preview, sign in through the Vercel URL, save a synthetic balance, restart the backend without replacing its volume, and confirm the balance remains visible after signing in again. Verify that a request to the backend API without the gateway secret is rejected, and that sign-out invalidates the app session. Document both live URLs, the container revision and the verification results in the Evidence Pack. Hosted retention and restore remain blocked under US-12-03.

## Public sample dashboard

The `demo/vercel-synthetic` branch is a separate read-only walkthrough for `finline-dt.vercel.app`. It opens directly into a synthetic household and uses the existing individual and family dashboard components. The sample includes investment and liability details, charts and both forecast windows. It requires no credentials or server-side database and does not accept personal records.

Generate the snapshots with `PYTHONPATH=. backend/.venv/bin/python scripts/generate_sample_demo.py`. The generator creates a disposable SQLite database and runs the same FastAPI routes used by the full application. The public artifact contains only synthetic dashboard responses. Build with `npm run build -- --mode sample` from `frontend/`. The Vercel build config uses this mode. Deploy only the frontend source, excluding the backend gateway from the public demo artifact. The authenticated SQLite demo stays on its own deployment branch and needs the separate persistent backend.
