# Deploy FinLife with Docker Compose and PostgreSQL

Use Docker Engine or Docker Desktop with Docker Compose v2. The deployment runs Nginx and FastAPI in separate images and keeps PostgreSQL 16 data in a named volume. The database and API have no published ports. Nginx serves the UI over HTTPS on loopback port 8443 and proxies same-origin API requests to FastAPI.

## Localhost configuration

Use the [localhost env template](../../finlife-postgres.env.example) if you need a new private env file. Keep your existing PostgreSQL password and set `FINLIFE_PUBLIC_ORIGIN=https://localhost:8443`.

Install [mkcert](https://github.com/FiloSottile/mkcert) to create and trust a certificate for this machine. From the repo root in PowerShell:

```powershell
New-Item -ItemType Directory -Force local/tls
mkcert -install
mkcert -cert-file local/tls/localhost.pem -key-file local/tls/localhost-key.pem localhost
docker compose --env-file local/finlife-postgres.env -f compose.postgres.yaml up --build --wait
```

On Linux, create the directory with `mkdir -p -m 700 local/tls` and give the container's unprivileged Nginx process read access with `chmod 644 local/tls/localhost-key.pem`. Keep the parent directory private. The certificate and key stay under the Git-ignored `local/` directory.

Open [https://localhost:8443](https://localhost:8443/). Nginx terminates TLS and forwards `/api/` to FastAPI on the internal network. Stop a previous local HTTPS proxy first if it is using port 8443. The Compose project and PostgreSQL volume names stay the same when upgrading an existing local stack.

## Provision an account and check startup

```sh
docker compose --env-file local/finlife-postgres.env -f compose.postgres.yaml ps --all
docker compose --env-file local/finlife-postgres.env -f compose.postgres.yaml exec backend \
  /app/.venv/bin/python -m app provision YOUR_USERNAME
```

Provision an account only if you need a new one. Use [the HTTPS health endpoint](https://localhost:8443/api/v1/health) to check API and database reachability. Inspect `migrate` logs if startup fails. Changing the env file's password after PostgreSQL has initialized does not rotate the existing database password.

## Data and release boundaries

- The separate SQLite Compose setup remains available with `docker compose up --build --wait`. The PostgreSQL setup creates a fresh database. Importing existing SQLite data requires a separate migration and reconciliation.
- Keep the PostgreSQL volume across restarts and redeployments. Use PostgreSQL-native backup tooling with access controls and restore drills. Test restores into an isolated database. Before accepting customer data, complete the [hosted account deletion release gate](m1-signoff.md#hosted-account-deletion-release-gate) and review production database roles, backup retention, and restore procedures. Hosted deletion execution stays disabled in this setup.
- Docker operators can read container environment variables. Restrict Docker access and protect the environment file. The bundled database role owns the database and runs migrations. Review role separation before any customer-data deployment.
