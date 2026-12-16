# M0 setup and verification implementation plan

> For agentic workers, use Superpowers executing-plans or subagent-driven-development to follow these tasks.

**Goal** — Make the documented first run work in an empty directory and run the same backend checks locally and in CI.

**Architecture** — Exercise the existing command-line interface and FastAPI factory with isolated SQLite databases. Keep the React bundle, API behavior, container images and schema unchanged.

**Tech stack** — Python 3.12, uv, pytest, FastAPI TestClient, Alembic, SQLite, Node.js 24 and GitHub Actions.

**Spec** — [M0-01 through M0-06](../02-plan/README.md#m0-application-foundation) and [foundation checks](../05-test/TDD.md#m0-foundation-checks). The owner approved setup, tests, CI and documentation on 15 December 2026. Broader hardening and hosted staging remain separate proposals.

## Global constraints

- Use synthetic data and installed dependencies offline. Never target a developer's database.
- Preserve the six M0 tasks and 66 planned stories. Keep M0-06 open until acceptance. M1 and M2 implementation remains blocked.

## Review focus

An absent parent directory must work. Repeating migration must preserve the first account. Test data must stay in the temporary database. Each owner must get 404 for the other sample. A revoked session must return 401. Keep test discovery independent of a developer's PYTHONPATH.

## 1. Reproduce and fix first run

- [x] Add `test_clean_setup` in `backend/tests/test_setup.py`. Use the documented command order with `FINLIFE_DB` under `tmp_path`. Verify the initial failure without migration.
- [x] In [local setup](README.md#running-the-m0-foundation), run `python -m app migrate` before provisioning, distinguish first run from restart and explain how to avoid a browser test port conflict.
- [x] Exercise migration, two prompted accounts, repeat migration and sign-in against the same temporary file. Check own access, cross-account denial and session revocation. Run `uv run --offline --no-sync python -m pytest -q tests/test_setup.py` from `backend/`.
- [x] Use the same module invocation for the full suite in [foundation CI](../../.github/workflows/foundation.yml) and the developer guide. Confirm collection and all tests pass with no PYTHONPATH override.
- [x] Run feature validation and commit the workflow, test, guide and [evidence](../CODEX-EVIDENCE-PACK.md) together.

## 2. Reconcile handoff evidence

- [x] Record the repository review, verification results and open gates in the [M0 handoff](m0-implementation-plan.md) and [tracker](../02-plan/m0-progress.csv). Keep design and product scope frozen.
- [x] Regenerate with `python3 scripts/export_linear_issues.py`. Update the existing six Linear issues by work item ID. Verify titles, milestones and statuses for all 72 rows and confirm M0-06 still blocks every M1 issue.
- [x] Run `python3 scripts/export_linear_issues.py --check`, `python3 scripts/validate_features.py` and `git diff --cached --check`. Commit planning and evidence together. Record any missing CI or sign-off separately.

The [handoff](m0-implementation-plan.md#handoff-order) tracks CI and sign-off separately. See the [browser walkthrough and offline results](../05-test/m0-setup-walkthrough.md) for local evidence.
