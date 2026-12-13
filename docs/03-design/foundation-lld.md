# FinLife Foundation low-level design

**Status:** Proposed for review · 13 December 2026

**Scope:** Milestone 1, BR-01 through BR-04 and BR-08 through BR-12.

**References:** [Frozen BRD v0.6](../01-requirements-gathering/BRD.md) · [HLD](HLD.md) · [Architecture diagrams](architecture-diagram.md) · [Completion tracker](../02-plan/completion-tracker.csv)

This design covers the offline Foundation, from signing in and creating financial records to forecasting cash flow, sharing selected items with family, and revoking access. Documents, advisor, models, news, quotes, and what-if simulations are Milestone 2 features. This document proposes implementation contracts while leaving release priorities and approval with the planning stage.

## Runtime and source layout

Use React, TypeScript and Vite in the browser, with FastAPI, Pydantic, SQLAlchemy, Alembic and SQLite on the backend. During development, proxy API calls through Vite. For the offline demo, FastAPI serves the built React assets and versioned API from one loopback origin. Bind to loopback by default. After dependencies are installed, start and test the application with outbound networking disabled. Use bundled assets and synthetic data.

| Proposed path | Responsibility |
| --- | --- |
| `frontend/src/app` | Route definitions, layout, session check and view scope |
| `frontend/src/features` | Account, inventory, dashboards, calendar, allocations and family screens |
| `frontend/src/api` | Typed API client from the FastAPI OpenAPI contract, plus consistent error handling |
| `backend/app/api/v1` | HTTP validation, authorization context and response mapping |
| `backend/app/services` | Transactions and use cases for authentication, inventory, sharing, exports and financial operations |
| `backend/app/domain` | Money, dated events, allocation, forecast and rule resolution without web or database dependencies |
| `backend/app/persistence` and `backend/alembic` | SQLAlchemy mappings, repositories and schema history |
| `tests` | Tracked unit, API, persistence and browser acceptance cases |

## Frontend design

### Design strategy

Build a consistent application shell with a clear Individual or Family scope indicator, primary navigation, and page-level actions. Start each dashboard with upcoming commitments and funding gaps, then offer chart and record drill-down. For first-time use, guide the user from an opening balance and a dated bill to a partial forecast.

| Decision | Proposed approach |
| --- | --- |
| Routing and composition | Use React Router for screen routes and authenticated layouts. Compose screens from shared navigation, forms, tables, status indicators and chart components. Keep feature-specific rules in their feature modules. |
| Styling and layout | Use bundled CSS with shared tokens for type, spacing, color and focus states. Start with a responsive layout for narrow screens. Keep text labels alongside status colors. |
| Data and state | Use TanStack Query for authorized server data, the URL for navigable filters, and local component state for form drafts. Derive request and response types from OpenAPI. Treat backend permissions and financial values as authoritative. |
| Form and error behavior | Validate obvious input in the browser and render server field errors beside the inputs. Preserve draft values on recoverable errors. Confirm destructive or sharing changes with the affected scope visible. |
| Charts and accessibility | Bundle Chart.js locally. Pair each key chart with a keyboard-accessible summary or table. Make focus visible, move focus to actionable error summaries, and support reduced motion. |

### Screens

| Route | Components and behavior |
| --- | --- |
| `/sign-in` | Sign-in form, field errors and retry state. Successful sign-in opens the Individual Dashboard. |
| `/dashboard` | Current net worth and cash, historical series, 30- or 90-day forecast, funding-gap explanations and a quick-start checklist. |
| `/inventory`, `/inventory/:id` | Search and category filters, instrument forms, dated values, related occurrences and per-item sharing controls. Include dedicated Investments and Liabilities filters or views. |
| `/calendar`, `/commitments/:id` | Due items and in-app reminders, payment history, partial payment entry, and income allocation preview. Dismissing a reminder leaves its obligation unchanged. |
| `/families/:id` | Shared dashboard, goals and bills, received and pledged amounts, shared forecasts and authorized drill-down. |
| `/families/:id/members`, `/invitations` | Admin sends or revokes account-bound invitations. Invited users accept in the app. Expose actions based on backend permissions. |
| `/settings/account` | Session actions, authorized exports and account deletion intent. |
| `/settings/diagnostics` | Recent activity for the signed-in user and troubleshooting details, described below. |

- Keep server state in a query cache keyed by authenticated user, individual or group scope, as-of date and horizon. Clear scoped data on sign-out or account change. Revalidate on scope changes and mutations. Recheck family access on tab focus and before opening detail or export. Use short-lived in-memory data for private content and no persistent browser cache for financial API responses.
- The backend returns permissions and computed money. Components use permissions for affordances while the backend enforces them. Parse and display money as decimal strings or integers in paise. Chart values may be adapted for plotting without using the chart library to compute balances or aggregate figures.
- Use accessible labels, keyboard controls, chart summaries and tables. Distinguish actual, expected and estimated with labels or line styles. Display loading, empty, stale, incomplete and denied states. Keep unsaved input on a conflict and prompt the user to refresh before retrying.

## API contracts

All application endpoints are under `/api/v1`. Use JSON with opaque IDs, ISO dates and explicit currency. Financial dates use the configured reporting timezone, initially proposed as Asia/Kolkata. Store audit and session timestamps in UTC. Use `null` for unknown values. Use a standard error body with `code`, `message`, field errors where applicable, and a request ID. Return 401 for missing or expired sessions, 403 for disallowed scope operations, 404 for records outside the caller's visibility, 409 for duplicate operations with conflicting input or stale versions, and 422 for validation failures.

| Endpoints | Contract |
| --- | --- |
| `POST /auth/session`, `GET /me`, `DELETE /auth/session` | Start, inspect and revoke the local browser session. Bootstrap or provision accounts locally with a documented procedure. |
| `GET/POST /instruments`, `GET/PATCH /instruments/{id}`, `POST /instruments/{id}/valuations` | List and update eligible instruments and append dated valuations. Owner and group scope are resolved server-side. Require the last seen version on edits. |
| `GET/POST /commitments`, `GET /occurrences`, `POST /occurrences/{id}/settlements` | Store schedules, list dated obligations and record actual receipts or payments. Mutation includes an idempotency key and writes payment and reconciliation effects together. |
| `PUT /occurrences/{id}/allocations`, `GET /reminders`, `POST /reminders/{id}/dismiss` | Replace one occurrence's funding assignments after checking eligibility and available amounts. Store reminder dismissal separately from payment status. |
| `GET /dashboard`, `GET /forecast` | Accept individual or group scope, as-of date and horizon. Return report coverage, rule versions, known and missing inputs, series, first gap, and authorized explanation details. |
| `GET/POST /families`, `POST /families/{id}/invitations`, `POST /invitations/{id}/accept`, `DELETE /invitations/{id}`, `DELETE /families/{id}/members/{userId}` | Create group, manage invitations and memberships, and handle departure. Invitation acceptance checks recipient, expiry and state atomically. |
| `PUT/DELETE /families/{id}/grants/{instrumentId}`, `GET/POST /families/{id}/contributions` | Manage item visibility independently of explicitly designated funding. A contribution can record amount and date without a source account. |
| `POST /exports`, `GET /exports/{id}/download`, `POST /account/deletion-requests` | Export based on current permissions and confirm eligibility again at download. Process deletion according to the approved retention policy. |
| `GET /me/activity` | Return the signed-in user's authorized, paginated activity. Support filters for date, category and outcome. Return an allowlisted event summary and reference for each entry. |

Use separate request and response schemas. For example, a forecast response can report `scope`, `as_of`, `horizon_days`, `currency`, `first_gap`, `series`, `missing_inputs` and `rule_versions`. With ₹20,000 opening cash and a ₹30,000 bill before a ₹15,000 receipt, the first gap amount is `1000000` paise. If opening cash is unknown, label the result incomplete and omit conclusions that depend on it. Retain separate fields for unallocated funding and actual projected liquidity shortfall.

## Persistence model and invariants

See the [database design](database-design.md) for the entity relationships, migration rules and hosted cutover checks.

| Entities | Fields and constraints |
| --- | --- |
| `users`, `sessions` | Normalized unique username, salted password hash, account status. Store session token hashes, expiry and revocation. |
| `families`, `memberships`, `invitations` | Group and user IDs, role, membership status, invite recipient, expiry and consumed or revoked timestamp. Unique membership per group and user. |
| `instruments`, `valuations` | Stable instrument ID, category, typed details, ownership, status and revision. Each instrument has a personal owner or group owner. Append dated values with currency, source and recording time. |
| `joint_interests`, `item_grants` | Member ownership references and disclosure grants refer to one canonical instrument. A grant stores group scope, who granted it, visibility, optional spending designation and revocation. Aggregate by instrument ID once. |
| `commitments`, `occurrences`, `settlements` | Store recurrence and payer separately from dated occurrences. Keep history on closure. Link partial or full receipts and payments with an effective date, amount and direction. Use stable occurrence keys to avoid duplicates on regeneration. |
| `allocations`, `contributions`, `goals`, `reminders` | Link assigned funds to specific occurrences. Track promised and received contributions separately and link any settlement to avoid counting it twice. Store goal targets and reminder dismissal independently. |
| `calculation_rules`, `audit_events`, `export_requests` | Versioned rule identity and effective range, source and review status. Store mutation metadata, access changes and export status. Avoid raw financial payloads in operational logs. |
| `user_activity_events` | Store a bounded user-facing projection with actor ID, event type, outcome, timestamp and request ID. Store a scope reference only if needed to recheck access. Keep diagnostic details out of this store. |

Use integer paise for money storage and Decimal for calculation intermediates with explicit rounding. Keep stable IDs, foreign keys, uniqueness constraints and indexed lookups by owner or group, instrument and date. Enable SQLite foreign keys and keep write transactions short. Use revision checks on edits and transaction-safe uniqueness for acceptance, event generation, and retried settlements. Add schema changes through Alembic and verify backup and restore. Keep SQLite-specific behavior inside persistence for a future PostgreSQL migration.

## Authorization and financial request flow

See the [security design](security-design.md) for account recovery, public hosting requirements and additional security acceptance checks.

1. Validate the session and build the request's individual or group scope. Check current membership, item grants and payer or editor authority. A family admin manages membership while individual disclosure stays with the owner.
2. For a write, load the authorized entity, check revision and idempotency, validate relationships in the same scope and commit the changes plus audit entry atomically. An allocation reserves eligible money. It creates no cash movement.
3. For a report, load authorized records first, select dated opening values, reconcile confirmed activity already represented in those values, and generate remaining eligible events. Resolve effective-dated rules, order events by approved availability rules, and label missing or uncertain inputs.
4. Return the dashboard and chart figures from the same scoped calculation inputs. Keep group contributions separate from the private source. After revocation, subsequent group requests and new downloads must exclude revoked items and derived amounts. Require sharing controls and export checks even when a record was seen earlier.

Use HTTP-only, expiring session cookies, request-forgery protection for writes and login throttling. Require secure cookies and HTTPS in hosted deployment. Reject cross-group IDs at service boundaries. Keep document access independent from instrument access once Milestone 2 is implemented. Confirm local recovery, retention and at-rest protections before importing real financial records.

## Logging and diagnostics

| Record | Content and access |
| --- | --- |
| Operational logs | FastAPI emits structured events for requests and failures. Include UTC timestamp, severity, operation or route template, outcome, duration and a server-generated request ID. Keep these logs local and available to the system operator through the console or a bounded rotating file. |
| Audit history | Record who changed a sharing grant, membership or jointly edited item, the action and timestamp. Record successful security-sensitive changes in the same transaction as the change. Expose relevant history only where the viewer is currently authorized to see it. |
| User activity | Show a sanitized view of the signed-in user's own actions, such as a forecast refresh, invitation acceptance, grant revocation or export request. A family admin receives the same diagnostics access as any other member. Exclude events tied to a family scope the user can no longer access. |

The **Diagnostics** screen shows a chronological list with timestamp, action, outcome and a reference ID. Let users filter the list and copy an allowlisted support summary for a selected event. An API failure shows a useful action and its request ID inline. A React error boundary provides a recovery screen for unexpected rendering errors. It may show a reference ID when available. Diagnostic collection stays local and the UI never uploads a support summary automatically.

Exclude credentials, session tokens, account identifiers, balances, documents, raw request bodies and query values from operational logs, user-visible diagnostics and copied support summaries. Keep stack traces restricted to operator logs and sanitize exception messages. Use explicit field allowlists before writing logs or returning activity, and redact before persistence. Agree rotation, retention and activity limits during design review.

## Foundation delivery and verification

| Order | Slice | Validation focus |
| --- | --- | --- |
| 1 | Offline startup, local sign-in and migrations | Fresh install, network disabled, expired session rejection and restore of synthetic data. |
| 2 | Inventory and dated activity | Unknown values, custom instruments, partial receipts, chit instalments after payout and no duplicate obligations. |
| 3 | Allocation, forecast, calendar and dashboards | Same inputs give the same gap. Late income, prior settlement, rule dates and missing balance cases agree across the forecast, calendar and charts. |
| 4 | Family planning, privacy and exports | Intended account accepts once. Members and admins cannot read private items. Joint records count once. Revocation removes the item from family totals and new exports. |

Use pytest for deterministic, persistence and API tests, and Playwright for offline, individual and family flows. Keep test IDs and callable selectors in the existing completion tracker. Include a narrow-screen and keyboard walkthrough and run the project validation gate. Production readiness and dates remain planning decisions.

For diagnostics, exercise a failed export and a successful sharing change. Verify that the UI request reference matches the operator log, another user cannot read the activity, and synthetic secrets and balances are absent from both logs and copied summaries. Verify that the same route works offline and that a family admin cannot access another member's diagnostics.

## Decisions to resolve in design review

Confirm account provisioning and recovery, session length, privacy and retention policy for local data, same-day cash ordering and stale thresholds, scope of loan calculations, ownership transfer and sole-admin succession, and which acceptance cases are mandatory for the first milestone. API routes, package structure and SQLite are design proposals until reviewed. Use service boundaries already described here to add background workers, private object storage, hosted models and PostgreSQL when the corresponding upgrade is approved.
