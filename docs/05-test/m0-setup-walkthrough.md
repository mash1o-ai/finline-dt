# M0 setup walkthrough

**16 December 2026 · Local verification of `caba82c` · Synthetic data only**

A developer can follow the [setup guide](../04-develop/README.md#running-the-m0-foundation) to create a local account. Before running the browser suite, free port 8765. The [two Chromium tests](../../frontend/tests/foundation.spec.ts) start their own temporary database and block external page requests. Both passed. The screens below come from the same run with `npm run test:browser -- --trace on`. Only the six selected frames are included. Keep complete traces private because they can contain credentials and sessions.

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

## Repeat the offline check

1. Use a disposable copy of the repository. Follow the [installation instructions](../04-develop/README.md#running-the-m0-foundation), including the browser installation in the test section. Leave the local service stopped.
2. Disable external network access for the test environment while keeping loopback available. For this run, one disposable Docker test container used `--network none` with installed dependencies, local Python, Node and Chromium. The only interface reported by `socket.if_nameindex()` was `lo`. The two-image Compose check ran separately.
3. From the root, run the following commands. The browser tests start the backend on port 8765. If using a system Chromium installation, set `FINLIFE_CHROMIUM` to its executable path first.

```sh
(cd backend && uv run --offline --no-sync python -m pytest -q)
(cd frontend && npm run lint && npm test && npm run build && npm run test:browser)
```

All nine backend tests, TypeScript checking, one component test, the build and two Chromium tests passed in isolation. The six frames above came from the separate traced run of the same browser cases.

## Limits

The [M0 review findings](../04-develop/m0-implementation-plan.md) and these frames support developer testing. A failed sign-in, a failed session check, keyboard-only use, screen reader announcements and mobile reflow still require separate checks. The recording cannot establish accessibility compliance or public deployment readiness. M0 acceptance remains open in the [tracker](../02-plan/m0-progress.csv).
