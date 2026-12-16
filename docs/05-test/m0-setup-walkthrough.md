# M0 setup walkthrough

**16 December 2026 · Local verification of `caba82c` · Synthetic data only**

A developer can follow the [setup guide](../04-develop/README.md#running-the-m0-foundation) to create a local account. Before running the browser suite, free port 8765. The [two Chromium tests](../../frontend/tests/foundation.spec.ts) start their own temporary database and block external page requests. Both passed. Screens 1–6 come from one run with `npm run test:browser -- --trace on`. A separate [rejected sign-in check](#m0-05-rejected-sign-in) supplied the seventh screenshot. Keep complete traces private because they can contain credentials and sessions.

## 1. Open FinLife signed out

**Passed.** The initial session request returned 401. The page showed the synthetic-data label, a sign-in form with visible field labels and no account content. For a first run, use the account created during provisioning.

![FinLife sign-in form with empty username and passphrase fields](m0-setup/01-sign-in.jpg)

## 2. Sign in

**Passed.** The session request and follow-up identity check both returned 200. The page named the synthetic user and offered three actions.

![Signed-in workspace showing the sample, diagnostics and sign-out actions](m0-setup/02-signed-in.jpg)

## 3. Open the sample record

**Passed.** The owner saw the protected sample. The separate [setup regression](../../backend/tests/test_setup.py) checks cross-account denial with two accounts.

![Protected sample beneath the workspace actions](m0-setup/03-sample.jpg)

## 4. Check diagnostics

**Passed with a readability concern.** Both activity entries matched the corresponding operation, status and request reference in the test server log. Raw route names and long references make the list harder to scan. A future review could test showing the action and result first, with the full reference available for troubleshooting. Check wrapping and reading order at narrow widths.

![Recent activity lists the identity and sample requests with status and reference](m0-setup/04-diagnostics.jpg)

## 5. Sign out

**Passed.** Sign-out returned 204 and the form reappeared without the sample or activity. The setup regression separately confirms a replayed session gets 401.

![Empty sign-in form after sign-out](m0-setup/05-sign-out.jpg)

## 6. Open the development API docs

**Passed for loading.** The independent Swagger test opened `/api/docs` and found the health operation. The page groups all six operations under “default”. The test did not exercise “Try it out” or validate the completeness of response schemas.

![Locally served Swagger UI with the six foundation operations](m0-setup/06-swagger.jpg)

## M0-05 rejected sign-in

**Passed.** A one-off Playwright check at `e531192` used the unchanged `caba82c` application with external page requests blocked. It is separate from the two Chromium tests in the repository.

Submitting invalid synthetic credentials returned 401 for `POST /api/v1/auth/session`. The visible alert, response body (`request_id`), `X-Request-ID` header and FastAPI log for that request all showed `000b582a53e12f992c7f7699`. Neither the error nor the captured logs exposed the test username, passphrase or numeric marker.

The sample button and activity list stayed hidden. Sign in remained enabled for retry. The test cleared both inputs before taking the screenshot.

![Sign-in form with empty fields and an Authentication required alert showing the matching reference](m0-setup/07-failed-sign-in.png)

## Repeat the offline check

1. Use a disposable copy of the repository. Follow the [installation instructions](../04-develop/README.md#running-the-m0-foundation), including the browser installation in the test section. Leave the local service stopped.
2. Disable external network access for the test environment while keeping loopback available. For this run, one disposable Docker test container used `--network none` with installed dependencies, local Python, Node and Chromium. The only interface reported by `socket.if_nameindex()` was `lo`. The two-image Compose check ran separately.
3. From the root, run the following commands. The browser tests start the backend on port 8765. If using a system Chromium installation, set `FINLIFE_CHROMIUM` to its executable path first.

```sh
(cd backend && uv run --offline --no-sync python -m pytest -q)
(cd frontend && npm run lint && npm test && npm run build && npm run test:browser)
```

All nine backend tests, TypeScript checking, one component test, the build and two Chromium tests passed in isolation. The traced run and rejected sign-in check ran separately.

## Limits

The [M0 review findings](../04-develop/m0-implementation-plan.md) and screenshots support developer testing. Recovery from a session check timeout or 503, keyboard-only use, screen reader announcements and mobile reflow still require separate checks. Log inspection for the rejected sign-in covered FastAPI only. Accessibility compliance and public deployment readiness remain unverified. The [M0 sign-off](../06-deliver/m0-signoff.md) covers offline development with synthetic data.
