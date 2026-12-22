# Deploy FinLife with Docker Compose and PostgreSQL

Use Docker Engine and Docker Compose v2 on a Linux host. The deployment runs Nginx and FastAPI in separate images and keeps PostgreSQL 16 data in a named volume. The database and API have no published ports. Nginx listens on loopback and serves the UI and same-origin API through the host's HTTPS reverse proxy.

## Configure and launch

1. Create a private environment file outside the checkout with permissions `0600`. Set `POSTGRES_PASSWORD` to a unique generated password, `FINLIFE_PUBLIC_ORIGIN` to your real HTTPS origin without a trailing slash, and optionally `FINLIFE_PORT` to a free loopback port. The default is 8700.
2. Configure an HTTPS reverse proxy on the Docker host to forward all paths to `http://127.0.0.1:8700`, preserve the request Host, and redirect external HTTP to HTTPS. Use your own certificate or a trusted certificate provider.
3. Run these commands from the repository root. The migration service must complete successfully before the API starts.

```sh
docker compose --env-file /path/to/finlife.env -f compose.postgres.yaml up --build --wait
docker compose --env-file /path/to/finlife.env -f compose.postgres.yaml ps --all
docker compose --env-file /path/to/finlife.env -f compose.postgres.yaml exec backend \
  /app/.venv/bin/python -m app provision YOUR_USERNAME
```

Open the configured HTTPS origin, sign in with the provisioned account, and verify that a synthetic record survives a backend restart. Use `/api/v1/health` to check API and database reachability. Inspect `migrate` logs if startup fails. Changing the environment password after PostgreSQL has initialized does not rotate the existing database password.

## Data and release boundaries

- The separate SQLite Compose setup remains available with `docker compose up --build --wait`. The PostgreSQL setup creates a fresh database. Importing existing SQLite data requires a separate migration and reconciliation.
- Keep the PostgreSQL volume across restarts and redeployments. Use PostgreSQL-native backup tooling with access controls and restore drills. Test restores into an isolated database. Before accepting customer data, complete the [hosted account deletion release gate](m1-signoff.md#hosted-account-deletion-release-gate) and review production database roles, backup retention, and restore procedures. Hosted deletion execution stays disabled in this setup.
- Docker operators can read container environment variables. Restrict Docker access and protect the environment file. The bundled database role owns the database and runs migrations. Review role separation before any customer-data deployment.
