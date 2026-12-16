# M0 implementation and handoff

**M0-06 remains open.** As of 16 December 2026, five [foundation tasks](../02-plan/m0-progress.csv) had local evidence on `phase-0-foundation`. M0 supports synthetic accounts, sessions, a protected sample and diagnostics. All [66 product stories](../02-plan/completion-tracker.csv) remain planned. The design and scope are frozen.

## Setup fixes and local results

The [setup review](m0-setup-verification.md) found two first-run problems. Provisioning failed when the database directory was absent, and bare pytest could not import `app` with `PYTHONPATH` unset. Commit `caba82c` corrected the [guide](README.md#running-the-m0-foundation) to migrate before provisioning and aligned local and [CI test commands](../../.github/workflows/foundation.yml) on `python -m pytest -q`. It added a regression test without changing the application.

The 15 December verification included a clean archive with `uv sync --locked` and `npm ci`. The application sources did not change between `f132bb3` and `caba82c`. See [commands](README.md#test-locations-and-commands) and [verification history](../CODEX-EVIDENCE-PACK.md).

| Task | Local evidence |
| --- | --- |
| M0-01 Frontend | At `f132bb3`, TypeScript, the production build, [one render test](../../frontend/tests/screen.test.tsx) and [two Chromium tests](../../frontend/tests/foundation.spec.ts) passed. Chromium exercised sign-in, protected access, diagnostics, sign-out and Swagger with external page requests blocked. |
| M0-02 Backend | [Compose smoke](../../backend/tests/container_smoke.py) passed through Nginx before and after backend restart on an isolated volume. The rebuilt `f132bb3` backend served Swagger locally. The Nginx image from [84169a4](https://github.com/mash1o-ai/finline-dt/commit/84169a4) was reused after checking its build inputs. |
| M0-03 Database | [Clean setup](../../backend/tests/test_setup.py) preserved both account IDs across a repeat migration. The [restore test](../../backend/tests/test_migrations.py) verified [Alembic revision `0001`](../../backend/alembic/versions/0001_foundation.py), account identity and foreign key enforcement. A prior-revision fixture applies once a second revision exists. |
| M0-04 Security | [Storage](../../backend/app/storage.py) hashes passphrases with Argon2. [Session tests](../../backend/tests/test_foundation.py) covered expiry, throttling, preview origin, cookies and CSRF. Each owner read their own sample, received 404 for the other and 401 on replay after sign-out. |
| M0-05 Diagnostics | The scoped activity test found the denied request only in its owner's activity. Earlier preview request IDs and statuses matched service logs. A separate [rejected sign-in check](../05-test/m0-setup-walkthrough.md#m0-05-rejected-sign-in) matched the visible 401 reference to the response body, header and FastAPI log. |
| M0-06 Tooling | All nine backend tests passed at `caba82c` with `PYTHONPATH` unset. The [frontend lint command](../../frontend/package.json) ran the same TypeScript check as the build. |

**Offline suite on 16 December** — After setup, the suite from a clean `caba82c` archive ran inside one Docker test container with `--network none`. Only loopback was available. All nine backend tests, TypeScript, one component test, the build and both Chromium tests passed with local FastAPI and synthetic SQLite. The two-service Compose smoke ran separately.

**Manual checks on 15 December** — A two-account restore preserved both IDs and passed SQLite integrity and foreign key checks. A corrupt database prevented startup. A synthetic 404 reference matched the log and owner activity, with no tested secrets observed. In a separate backend-only run with Docker `--network none`, migration, startup, health, Swagger assets, sign-in, session read, sign-out and subsequent 401 passed.

## Review findings for consideration

These proposals are outside the approved setup work. The Product Design review used the source code and [six frames from the browser tests](../05-test/m0-setup-walkthrough.md). The seventh screenshot documents the separate M0-05 check. Interactive accessibility testing remains open. The [UI pack](../03-design/ui-design-pack.md) is unchanged.

| Priority and finding | Proposed verification if approved |
| --- | --- |
| First · API contracts | A temporary-database probe found empty schemas for all five JSON 200 responses in [FastAPI](../../backend/app/main.py). OpenAPI advertises `HTTPValidationError` for sign-in, but an empty request object returned 422 with `code`, `message` and `request_id`. Specify response models and validate actual payloads against OpenAPI, including the `X-Request-ID` response header and safe errors. |
| First · Session recovery | [App.tsx](../../frontend/src/App.tsx) treats every initial session check failure as signed out. Test that 401 prompts sign-in while a timeout or 503 offers a keyboard-accessible retry, hides protected content and recovers after success. |
| Next · Diagnostics readability | Activity rows combine a raw route, status and reference. Try plain-language action and outcome labels. At narrow widths and 200% zoom, verify the full reference remains readable, selectable and traceable to the log. |
| Next · Code organization | `app/main.py` combines routes, session SQL and diagnostics. `App.tsx` combines requests, session state and rendering. If separated, rerun the owner isolation and session tests and verify sign-out clears the sample and activity. |
| Before scaling | SQLite permits one writer at a time. Activity uses a process-local queue of 100 events. Exercise competing writes, restart and multiple workers. Check for lost updates, measure lock waits and confirm which owner events survive each restart. |
| Before public hosting · Proxy logs | [Nginx](../../frontend/nginx.conf) inherits the image's access log format. Its `$request` field can record IDs in paths and values in query strings. If hosting is approved, send synthetic markers through the proxy and check its logs separately from FastAPI. Verify that sensitive values are omitted or redacted. |
| Before broader access | Local startup binds to loopback. HTTPS preview requires a configured origin and uses Secure partitioned cookies. Test the intended preview browser, reject other origins and verify revocation. Only if public hosting is approved, verify [public launch checks](../03-design/security-design.md#public-launch-checks), including private storage, recovery and redaction. |

## Handoff order

1. Check [GitHub Actions](https://github.com/mash1o-ai/finline-dt/actions) for the exact candidate. The 15 December lookup found no runs for remote tip `84169a4`. Record both workflow results and the reviewed commit.
2. Obtain explicit owner acceptance and record it in the [Evidence Pack](../CODEX-EVIDENCE-PACK.md) before closing [M0-06](https://linear.app/m-codex/issue/M-7/m0-06-tooling-and-handoff).
3. Integrate the accepted commit into `phase-1-foundation` and confirm approval before M1 feature work. M2 requires M1 acceptance and integration. Review capacity against the [16 M1 estimates before 15 December 2026](../02-plan/README.md#current-milestone-progress). No schedule changed.
