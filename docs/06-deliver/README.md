# Deliver

For local deployment from `main`, start Docker and run `python run.py` from the repository root. Follow the [launcher guide](docker-postgresql.md#one-command-localhost-setup) for account setup, upgrades and health checks.

Review the [M1 UI approval record](m1-ui-approval.md) for the refreshed interface, story-by-story results, API evidence and product owner decision.

The [M0 sign-off](m0-signoff.md) covers the local development foundation. The [M1 sign-off](m1-signoff.md) covers the offline personal and family planning POC and records the [hosted deletion release gate](m1-signoff.md#hosted-account-deletion-release-gate). Product release and hosted deployment with customer data remain pending.

The [CI/CD and DevOps plan](ci-cd-devops.md) defines milestone checks, local delivery, and the proposed hosted promotion and rollback process.

[Vercel deployment feasibility](vercel-feasibility.md) covers a static preview, an authenticated hosted preview, and the changes required for a durable hosted release.

The [Docker Compose with PostgreSQL guide](docker-postgresql.md) covers configuration, startup, provisioning, and the hosted release boundary.

Keep the release checklist, release notes, deployment and rollback instructions, post-deployment verification, and operational handoff here.

Record the release decision and the deployed version. Complete the stage after smoke checks and handoff, with remaining issues assigned to owners.
