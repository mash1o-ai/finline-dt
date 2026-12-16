# M0 foundation sign-off

**Accepted on 16 December 2026 for offline development with synthetic data.** At the project owner's request, Codex signed off all six [foundation work items](../02-plan/m0-progress.csv) on `phase-0-foundation`.

The accepted revision is [`199ebd69c58a1afa016123df0390c577c4aeb6c9`](https://github.com/mash1o-ai/finline-dt/commit/199ebd69c58a1afa016123df0390c577c4aeb6c9) with [Alembic revision 0001](../../backend/alembic/versions/0001_foundation.py). The sign-off commit records the decision separately so that the tested revision remains identifiable.

## Acceptance evidence

Both GitHub Actions runs passed on the accepted revision.

- [Feature validation](https://github.com/mash1o-ai/finline-dt/actions/runs/49690054498) checked 16 features, 66 planned story and test pairs, and consistency of the tracker and Linear export.
- [M0 foundation](https://github.com/mash1o-ai/finline-dt/actions/runs/49690054450) passed the backend and frontend checks, Chromium tests and two-image Compose smoke test.

| Item | Verified outcome |
| --- | --- |
| M0-01 Frontend | The React build and component test passed. Chromium verified sign-in, protected content, diagnostics and sign-out. |
| M0-02 Backend | FastAPI served the protected API, health, Swagger assets and OpenAPI locally. The Nginx proxy passed the container check. |
| M0-03 Database | Fresh and repeat migration preserved account identity. Restore and foreign key checks passed. A previous-version upgrade test applies when a second revision exists. |
| M0-04 Security | Two accounts could read only their own samples. Tests covered throttling, expiry, CSRF, preview origin and revocation. |
| M0-05 Diagnostics | A rejected sign-in showed the same reference in the browser, response and FastAPI log. The error and captured application logs excluded the supplied test values. |
| M0-06 Handoff | Nine backend tests, one component test, type checking, build and two browser tests passed locally. The installed suite also passed with only loopback available at `e531192`. The application, tests and workflow files were unchanged through `199ebd6`. |

See the [setup commands](../04-develop/README.md#running-the-m0-foundation), [test walkthrough](../05-test/m0-setup-walkthrough.md) and [Evidence Pack](../CODEX-EVIDENCE-PACK.md#m0-handoff-review) for reproduction and review history.

## Boundaries and next milestone

This decision covers the local foundation only. Real financial data, public hosting and production release require separate approval. [Open findings](../04-develop/m0-implementation-plan.md#review-findings-for-consideration) include Nginx request logging, incomplete OpenAPI response schemas, session recovery, accessibility and database concurrency. Required GitHub merge checks remain unenforced.

All 66 product stories remain planned. Integrate the accepted baseline into `phase-1-personal-family-planning` and obtain explicit authorization before starting M1 feature development. M2 remains dependent on M1 acceptance and integration.
