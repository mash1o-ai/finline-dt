# FinLife

FinLife is an India-first personal finance platform for tracking net worth, upcoming commitments, and how income covers obligations.

The design baseline is frozen. The [M0 foundation](docs/04-develop/m0-implementation-plan.md) passed local checks on `phase-0-foundation`. [M0-06](https://linear.app/m-codex/issue/M-7/m0-06-tooling-and-handoff) remains open for CI results and owner sign-off. Product development is blocked.

| Milestone | Scope |
| --- | --- |
| M0 | Offline React and FastAPI foundation, SQLite and Alembic, local security, diagnostics, and CI |
| M1 | Personal finance, dashboards, forecasting, and family planning |
| M2 | Document imports, simulations, assistant, market pricing, and support |

- [Delivery plan and milestone gates](docs/02-plan/README.md)
- [Requirements baseline](docs/01-requirements-gathering/BRD.md)
- [Frozen design and UI design pack](docs/03-design/README.md)
- [Development handoff](docs/04-develop/README.md)
- [Test design](docs/05-test/TDD.md) and [M0 browser walkthrough](docs/05-test/m0-setup-walkthrough.md)
- [Codex Evidence Pack](docs/CODEX-EVIDENCE-PACK.md)

See [local setup and test commands](docs/04-develop/README.md#running-the-m0-foundation) to run the M0 foundation. See [Docker Compose setup](docs/04-develop/README.md#running-m0-with-docker-compose) for the separate Nginx and Python images.
