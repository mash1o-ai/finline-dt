# FinLife M1 development API

Use only synthetic records in an isolated local database. Swagger executes real requests, including destructive actions. The [development setup](README.md) and [PostgreSQL guide](../06-deliver/docker-postgresql.md) describe provisioning and startup.

| Environment | Interactive reference | OpenAPI 3.0.3 |
| --- | --- | --- |
| Local FastAPI with built React app | [Swagger](http://127.0.0.1:8765/api/docs) | [JSON](http://127.0.0.1:8765/api/openapi.json) |
| SQLite Compose | [Swagger](http://127.0.0.1:8700/api/docs) | [JSON](http://127.0.0.1:8700/api/openapi.json) |
| PostgreSQL Compose | [Swagger](https://localhost:8443/api/docs) | [JSON](https://localhost:8443/api/openapi.json) |

### Verify a session

1. Use **Try it out → Execute** on `GET /api/v1/health`. Expect 200 and `{"status":"ok"}`. Before login, `GET /api/v1/me` returns 401.
2. Sign in through the UI on the **same origin** or use `POST /api/v1/auth/session` with your test username and password. A 200 sets an HttpOnly cookie. The browser supplies it automatically. Leave Swagger's cookie authorization box empty. Local HTTP uses `finlife_session`. Configuring a public HTTPS origin selects `__Host-finlife_preview`. Changing protocol, host or port can cause 403.
3. Execute `GET /api/v1/me`. Copy the current session's `csrf_token` only into operations marked with the required `X-CSRF-Token` header. Do not save it in logs, links or screenshots.
4. Compare `GET /api/v1/dashboard?horizon_days=30` with `GET /api/v1/forecast?horizon_days=30` for the same date and scope. Check the first gap, opening observations and missing inputs. Amounts ending in `_paise` are integer paise. Divide by 100 for INR. A missing amount is unknown. Use ISO calendar dates.
5. To exercise a write, use `POST /api/v1/families` with `{"name":"Test household"}` and the CSRF header. Expect 201. Check membership with `GET /api/v1/families`. This persists a group. Use a disposable account.
6. Execute `DELETE /api/v1/auth/session` with the CSRF header. Expect 204 with no body and then 401 on `GET /api/v1/me`. Reload other clients that did not initiate logout through React.

### Find a workflow

All routes below are relative to `/api/v1`. Swagger lists each verb, request payload, headers and success status. Nested financial records vary with scope, role and missing inputs. The schema documents their top-level structure and leaves some nested objects open.

| UI area | Operations to look up |
| --- | --- |
| Home and Reports | `/dashboard`, `/families/{family_id}/dashboard`. The personal report uses dashboard cash flows. Browser CSV and print are distinct from account exports. |
| My money, Investments, Liabilities | `/instruments`, valuations, events, `/inventory/summary`, family grants and shared items |
| Entry and Calendar | `/commitments`, materialization, `/occurrences`, settlements, reminders and income allocations. Dismissing a reminder keeps the bill. |
| Forecast and Loans | `/forecast`, `/calculation-rules`, accrual, `/loan-rates/preview`, loan revisions and `/loan-plans`. Review the proposed schedule before resubmitting it as approved. |
| Family | `/families`, invitations, members, admin transfer, planning records, history, payments and contributions |
| Account | `/me/exports`, `/me/deletion-request`, `/me/activity`. Export download checks permissions again. Local deletion execution requires the retention-enabled profile. Hosted deletion stays blocked. |

For operations marking `Idempotency-Key` as required, use a distinct opaque key per intended action. Retry the same action with its original key and payload. Do not reuse it for another payment.

### Troubleshoot requests

Errors include `code`, `message` and `request_id`. The response's `X-Request-ID` identifies the same request. Share that reference with support. Keep personal details, passwords, tokens and exported records out of diagnostics.

| Status | Next step |
| --- | --- |
| 401 | Check credentials or sign in again. |
| 403 | Verify the exact origin, current CSRF header, passphrase confirmation and permissions. |
| 404 | Check the identifier and current access. Private resources can appear unavailable. |
| 409 | Refresh the record and check revision, idempotency key and business constraints before retrying. |
| 422 | Check required fields, dates, amounts and input combinations. |
| 429 | Wait before retrying. |
| 503 | Check service health, migrations and server diagnostics using the request ID. |

### Repeat the contract audit

Run the [foundation tests](../../backend/tests/test_foundation.py) and [browser suite](../../frontend/tests/foundation.spec.ts) with the project test environment. The deeper check uses a test-only validation dependency. The first run needs package access unless the validator is already cached. It runs in CI and leaves the application runtime unchanged. From the repository root with uv and the backend dependencies installed, run the following.

```sh
uv run --project backend --locked --no-sync --with openapi-spec-validator==0.9.0 python scripts/check_m1_api.py
```

The [audit](../../scripts/check_m1_api.py) validates the OpenAPI specification and compares responses observed during the registered M1 tests against schemas. It also runs the [supplemental API test](../../tests/test_m1_api_contract.py) and fails if any operation has no observed success. Client errors are checked against the shared error schema. It does not exercise every authorization combination or prove production readiness.

## Initial asset value

**My money → Add an item** opens a private form. Accounts, other assets and investments accept an optional current value and date. For investments enter the total holding value in INR. Cost basis is separate. Use **Update value** on the selected item for later observations. The history table retains prior observations.

`POST /api/v1/instruments` accepts an optional `initial_valuation` in the same transaction as the item. Omitting it leaves the value unknown. A zero amount is a known value. Example for a property worth ₹75 lakh, with the API amount in paise:

```json
{"category":"asset","kind":"Property","label":"Home","initial_valuation":{"observed_on":"2026-12-01","amount_paise":750000000}}
```
