# FinLife CI/CD and DevOps plan

## Current checks on 16 December 2026

The pre-commit hook checks the staged snapshot. GitHub Actions defines two workflows for pushes and pull requests.

- [Feature validation](../../.github/workflows/feature-validation.yml) checks requirements, trackers and the generated Linear export.
- [M0 foundation](../../.github/workflows/foundation.yml) installs locked dependencies, runs backend and component tests, builds the frontend, runs Chromium tests and checks the two services through Compose. The [frontend scripts](../../frontend/package.json) use `tsc --noEmit` for both `lint` and the type check in `build`. There is no separate linter.

The [installed local suite](../04-develop/m0-implementation-plan.md) passed with only loopback available. The CI workflow blocks external page requests in Chromium. It does not disable external networking for the entire job. Both [M0 acceptance runs](m0-signoff.md#acceptance-evidence) passed at `199ebd6`. GitHub denied the earlier ruleset request, so the required merge check remains unenforced. Deployment is a proposal.

## Branch and promotion flow

Use short-lived work branches and pull requests into the active milestone branch. The foundation branch is `phase-0-foundation`. Promote the accepted M0 commit into `phase-1-personal-family-planning` before M1 work begins. Integrate the accepted M1 baseline into `phase-2-intelligence` before dependent work. Keep `main` as the release baseline and publish release artifacts from reviewed commits.

Before merging, confirm the expected checks passed on the latest revision, review the affected acceptance cases and record evidence. Make passing checks and review mandatory in GitHub when the repository can enforce them. Until then, apply the gate through review and record the lack of server-side enforcement in release evidence.

## Continuous integration

| Milestone | Required verification once implemented |
| --- | --- |
| M0 Foundation | Keep the requirements gate. Install from lock files. Run frontend lint, TypeScript checks and production build. Run backend tests and SQLite migration checks. Exercise same-origin startup, local sign-in and authorization with a browser smoke test. After installation, block external egress while allowing loopback to verify the offline workflow. |
| M1 Product features | Run all accepted M0 checks, then test financial calculations, wallet and income reconciliation, family membership and item sharing, charts and exports. Include cross-account access, revocation, partial payments and missing forecast inputs. |
| M2 Documents and integrations | Run the full regression suite with synthetic uploads and provider fixtures. Check document linking, access isolation, extraction review, answer citations and consent. Run live provider checks separately only when authorized. |

- Run the gate against the exact commit under review. Cancel superseded validation runs for the same branch or PR, and preserve results for the latest commit.
- Keep pull request jobs read-only by default and run without deployment credentials or real user data. Use narrowly scoped permissions, pinned action versions and dependency locks. If a check cannot run, record the reason and disposition before release.
- Run a fresh migration and an upgrade from a supported prior fixture when schema changes. Verify backup restoration before relying on it. Add PostgreSQL migration, authorization and financial regression checks before hosted deployment. See the [database design](../03-design/database-design.md#alembic-migration-versioning).

## Offline POC delivery

After accepting a milestone, build a versioned local-run bundle from the accepted commit. Include frontend assets, dependency manifests, migrations, a synthetic seed procedure and setup instructions. Record the commit and schema revision with the artifact. Verify install and startup on a clean machine or equivalent job, then run the core smoke test with network access blocked after setup.

Deliver the local POC through a reviewed release artifact. The local runtime requires no paid services, API keys or hosted accounts. GitHub Actions and any hosted deployment have their own usage limits and costs.

## Hosted delivery and rollback

See the [Vercel feasibility assessment](vercel-feasibility.md) for deployment options, runtime and storage dependencies, and preview acceptance checks.

1. **Build once:** Produce an immutable artifact from the accepted commit. Record build inputs, artifact digest and migration revision.
2. **Stage:** Deploy that artifact to a separate staging environment with synthetic data. Use isolated, least-privilege credentials. Apply reviewed migrations before starting the matching app version. Verify health, authorization and financial smoke tests.
3. **Approve:** Confirm launch readiness, backup and restore evidence, rollback compatibility, and the release owner. Promote the same tested artifact to production through a gated deployment job. Use short-lived deployment credentials where supported.
4. **Verify:** Run post-deployment health, sign-in and scoped access checks. Review error rate and migration status. Record the release decision and supporting run links.
5. **Recover:** Stop promotion if checks fail. Redeploy the prior artifact only when the migrated schema remains compatible. Otherwise use the tested forward repair or restore procedure, including review of potential data loss. Recheck restored balances and permissions.

Before enabling public deployment, agree environments, cost limits, incident ownership, alert thresholds and recovery targets. Apply the [public security checks](../03-design/security-design.md#public-launch-checks).

Before any hosted release accepts real customer data, require approval and staging evidence for the [hosted account deletion release gate](m1-signoff.md#hosted-account-deletion-release-gate).

## Milestone handoff evidence

Record the accepted commit or PR, CI run, passing and skipped checks, schema revision, artifact version if produced, and any blocker in the [Codex Evidence Pack](../CODEX-EVIDENCE-PACK.md). Link product acceptance results to the [completion tracker](../02-plan/completion-tracker.csv). Follow the [M0 handoff order](../04-develop/m0-implementation-plan.md#handoff-order) for CI evidence, owner acceptance and integration.
