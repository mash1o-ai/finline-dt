# Deploy FinLife with Docker Compose and PostgreSQL

Use Docker Engine or Docker Desktop with Docker Compose v2 and BuildKit enabled. The deployment runs Nginx and FastAPI in separate images and keeps PostgreSQL 16 data in a named volume. The database and API have no published ports. Nginx serves the UI over HTTPS on loopback port 8443 and proxies same-origin API requests to FastAPI.

## One-command localhost setup

Use [the main branch checkout instructions](../../README.md#run-locally-with-docker) for a new installation. Start Docker Desktop or Docker Engine. From the repository root, check `docker compose version` and `docker info` before running the launcher in an interactive Python 3.10+ terminal. The first build needs network access for images and dependencies.

```sh
python run.py
```

The launcher configures PostgreSQL using a generated password, sets a stable key for encrypted AI configuration, builds both images, creates a localhost TLS certificate if needed, and waits for migrations and service health checks. The first run prompts you to choose and confirm a 12–256 character passphrase for `finlife`. For a different account, use `python run.py --username YOUR_USERNAME`. The launcher starts with an empty ledger on a fresh database.

Open [https://localhost:8443](https://localhost:8443/) and sign in. The generated certificate is self-signed. If your browser does not trust it, install a trusted localhost certificate with mkcert using the steps below. The launcher does not change system trust settings.

Re-run the command to rebuild and restart. It reuses the PostgreSQL volume, the environment file at `local/finlife-postgres.env`, and the TLS files under `local/tls/`. When the requested username already exists, the launcher keeps its password. Keep the environment file private and retain its database password and AI encryption key when upgrading.

### Upgrade an existing PostgreSQL installation

1. Back up the database and protect a copy of `local/finlife-postgres.env` and `local/tls/`. If the database already exists but the env file is missing, recover the original credentials before launching. A generated password cannot unlock an existing volume.
2. Use the same checkout and Compose project. Check `git status --short` and resolve local edits first. Run the commands below one at a time and stop if any fails.

```sh
git switch main
git pull --ff-only origin main
python run.py
```

Use the same `--username` as before for a custom login. An unknown username starts new account provisioning. The launcher rebuilds the frontend and backend, runs the Compose migration service and waits up to 180 seconds for startup. Skip manual migration and provisioning when the launcher succeeds.

### Verify and stop

Wait for **FinLife is ready**. Open [API health](https://localhost:8443/api/v1/health) and confirm a successful response. Sign in at [https://localhost:8443](https://localhost:8443/), open Home and verify your existing records after an upgrade. Use the same HTTPS hostname for UI and API requests. Plain HTTP, a different port or an IP address can cause TLS or sign-in errors.

```sh
docker compose --env-file local/finlife-postgres.env -f compose.postgres.yaml ps --all
docker compose --env-file local/finlife-postgres.env -f compose.postgres.yaml logs --tail 60 db migrate backend frontend
```

Expect healthy database, backend and frontend services. The migration job exits with code 0 on success. If a build or migration fails, inspect the logs and correct the cause before rerunning the launcher. Do not remove the volume as a troubleshooting step.

To stop the stack while retaining data, run the following command. Use `python run.py` to start again.

```sh
docker compose --env-file local/finlife-postgres.env -f compose.postgres.yaml stop
```

## Manual localhost configuration

Use the [localhost env template](../../finlife-postgres.env.example) if you need a new private env file. Keep your existing PostgreSQL password and set `FINLIFE_PUBLIC_ORIGIN=https://localhost:8443`.

Install [mkcert](https://github.com/FiloSottile/mkcert) to create and trust a certificate for this machine. From the repo root in PowerShell:

```powershell
New-Item -ItemType Directory -Force local/tls
mkcert -install
mkcert -cert-file local/tls/localhost.pem -key-file local/tls/localhost-key.pem localhost
docker compose --env-file local/finlife-postgres.env -f compose.postgres.yaml up --build --wait
```

On Linux, create the directory with `mkdir -p -m 700 local/tls` and give the container's unprivileged Nginx process read access with `chmod 644 frontend/nginx-localhost.conf local/tls/localhost.pem local/tls/localhost-key.pem`. Keep the parent directory private. The certificate and key stay under the Git-ignored `local/` directory.

Both Compose stacks wait for the frontend to reach the API through Nginx. The internal HTTPS probe skips certificate verification for the loopback endpoint only. CI separately verifies the certificate with a trusted test CA. If the frontend fails to start, run `docker compose --env-file local/finlife-postgres.env -f compose.postgres.yaml logs frontend`. A permission error on `default.conf` refers to the mounted `frontend/nginx-localhost.conf`.

Open [https://localhost:8443](https://localhost:8443/). Nginx terminates TLS and forwards `/api/` to FastAPI on the internal network. Stop a previous local HTTPS proxy first if it is using port 8443. The Compose project and PostgreSQL volume names stay the same when upgrading an existing local stack.

## Provision an account and check startup

```sh
docker compose --env-file local/finlife-postgres.env -f compose.postgres.yaml ps --all
docker compose --env-file local/finlife-postgres.env -f compose.postgres.yaml exec backend \
  /app/.venv/bin/python -m app provision YOUR_USERNAME
```

Provision an account only if you need a new one. Use [the HTTPS health endpoint](https://localhost:8443/api/v1/health) to check API and database reachability. Inspect `migrate` logs if startup fails. Changing the env file's password after PostgreSQL has initialized does not rotate the existing database password.

## Local verification on a small Docker disk

On a fresh test stack, if Docker runs out of space keeping a stopped migration container, build the images and run the migration as a disposable job. Wait for each command to succeed before proceeding. Use the normal startup above for routine deployments.

```sh
finlife_compose() {
  docker compose --env-file local/finlife-postgres.env -f compose.postgres.yaml "$@"
}
finlife_compose build frontend backend &&
  finlife_compose up --wait db &&
  finlife_compose run --rm --no-deps migrate &&
  finlife_compose up --wait --no-deps backend frontend
```

[Container CI](../../.github/workflows/foundation.yml) provisions a temporary account and sets `FINLIFE_TEST_M1=1` to create a loan and verify the schedule, calendar, dashboard and forecast. Use this option only with an isolated test database. The PostgreSQL job repeats the check after a database restart.

## Data and release boundaries

- The separate SQLite Compose setup remains available with `docker compose up --build --wait`. The PostgreSQL setup creates a fresh database. Importing existing SQLite data requires a separate migration and reconciliation.
- Keep the PostgreSQL volume across restarts and redeployments. Use PostgreSQL-native backup tooling with access controls and restore drills. Test restores into an isolated database. Before accepting customer data, complete the [hosted account deletion release gate](m1-signoff.md#hosted-account-deletion-release-gate) and review production database roles, backup retention, and restore procedures. Hosted deletion execution stays disabled in this setup.
- Docker operators can read container environment variables. Restrict Docker access and protect the environment file. The bundled database role owns the database and runs migrations. Review role separation before any customer-data deployment.
