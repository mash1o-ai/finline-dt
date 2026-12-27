# FinLife

**Current stage · [M3 P3](docs/04-develop/m3-p3.md)** adds family chat, scan review, tax estimates, long-term projections, dictation and emergency instructions. Migrate to revision `0024` and rebuild the backend for OCR. [Try the demo](docs/04-develop/m3-p1.md) for guided entry, bank reconciliation, cash explanations and purchase planning.

AI settings · Choose Local only, Hosted with approval, or AI off under **Account and data → AI models and privacy**. Hosted requests require a review of the data before sending. See the [P0 guide](docs/04-develop/m3-p0.md) and [ranked backlog](docs/02-plan/m3-user-stories.md).

FinLife is an India-first personal finance platform for tracking net worth, upcoming commitments, and how income covers obligations.

Select **Home → Mind map** for the personal or family view. [Try the training walkthrough](docs/05-test/mind-map-training.md) to load a sample portfolio, explore linked costs and recover a saved version. Apply backend migrations before starting the updated service.

## Run locally with Docker

Start Docker Desktop, then run `python run.py` to configure PostgreSQL, build FinLife, and create a sign-in account. Open [https://localhost:8443](https://localhost:8443/). See the [Docker setup guide](docs/06-deliver/docker-postgresql.md#one-command-localhost-setup) for certificate and account options.

The design baseline is frozen. The [M0 foundation](docs/06-deliver/m0-signoff.md) was signed off on 16 December 2026 at `199ebd6` on `phase-0-foundation` for local development with synthetic data. [M1 is complete](docs/06-deliver/m1-ui-approval.md) for local use as of 22 December 2026. Hosted deletion remains a separate release gate. See the [M1 implementation plan](docs/04-develop/m1-implementation-plan.md).

| Milestone | Scope |
| --- | --- |
| M0 | Offline React and FastAPI foundation, SQLite and Alembic, local security, diagnostics, and CI |
| M1 | Personal finance, dashboards, forecasting, and family planning |
| M2 | Document imports, simulations, assistant, market pricing, and support |
| M3 | P0–P3 cover 38 ranked stories for local evaluation. Release review remains open. |
| M4 | [Business and self-employed financial management](docs/02-plan/m4-user-stories.md) · Eight planned features across P0–P2. |

- [Delivery plan and milestone gates](docs/02-plan/README.md)
- [Requirements baseline](docs/01-requirements-gathering/BRD.md)
- [Frozen design and UI design pack](docs/03-design/README.md)
- [Development handoff](docs/04-develop/README.md)
- [Test design](docs/05-test/TDD.md) and [M0 browser walkthrough](docs/05-test/m0-setup-walkthrough.md)
- [Codex Evidence Pack](docs/CODEX-EVIDENCE-PACK.md)

See [local setup and test commands](docs/04-develop/README.md#running-the-m0-foundation) to run the M0 foundation. See [Docker Compose setup](docs/04-develop/README.md#running-m0-with-docker-compose) for the separate Nginx and Python images.

## PostgreSQL account deletion

See the [opt-in setup and restore runbook](docs/06-deliver/hosted-deletion.md). Hosted release approval remains open.
