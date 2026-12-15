# Development handoff

The [design baseline](../03-design/README.md) is frozen. At kickoff, branch from the latest `main` into `phase-0-foundation` and use the [six M0 work items](../02-plan/README.md#m0-application-foundation) to guide development.

- Set up separate `frontend/` and `backend/` folders. Keep business rules, calculations and authorization in the backend, with versioned migrations in `backend/alembic/`.
- Use synthetic accounts and data. Verify the installed application runs offline.
- Follow the [test design](../05-test/TDD.md) and [CI/CD plan](../06-deliver/ci-cd-devops.md). Record work item IDs, pull requests, test results and migration evidence in the [Codex Evidence Pack](../CODEX-EVIDENCE-PACK.md).
- Accept M0 and integrate its baseline into `phase-1-foundation` before M1 feature work. Accept and integrate M1 before starting M2 on `phase-2-intelligence`.
