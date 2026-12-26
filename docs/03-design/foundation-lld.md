# FinLife Foundation low-level design

**Status:** Frozen design baseline · 2026-12-15

**Scope:** M0 runtime and controls, M1 product contracts, and [implemented M2 contracts](#implemented-m2-contracts) alongside future proposals. See the [delivery plan](../02-plan/README.md).

**References:** [Frozen BRD v0.6](../01-requirements-gathering/BRD.md) · [HLD](HLD.md) · [Architecture diagrams](architecture-diagram.md) · [Completion tracker](../02-plan/completion-tracker.csv)

M0 delivers the offline foundation using synthetic accounts and a protected placeholder. M1 adds personal and family finance under BR-01–04 and BR-08–12. M2 extends those contracts under BR-05–07 and BR-13–16.

## Milestone boundaries

| Area | M0 | M1 |
| --- | --- | --- |
| Frontend | Local navigation, sign-in, protected placeholder and diagnostics. | Replace the placeholder with the individual dashboard. Add inventory, calendar, family and account data screens below. |
| API | `GET /api/v1/health`, session endpoints, `GET /api/v1/me`, sanitized own activity, and a protected synthetic ownership check. | Add the financial, family, export and deletion contracts below. |
| Storage | Users, sessions, sanitized activity and a synthetic ownership record. Verify migration and restore with fixture accounts. | Add the domain tables below through Alembic. Preserve account identity and ownership when upgrading. |
| Testing | Build and lint, migration and restore, sign-in and sign-out, account isolation and offline browser smoke. | Keep M0 checks and add calculations, settlement idempotency, sharing revocation, export isolation and accessible charts. |

The following contract tables describe M1 unless the operation is assigned to M0 above. In M0 a successful sign-in opens the protected placeholder.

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

## M1 implementation details

### Transactions and contracts

| Operation | Required behavior |
| --- | --- |
| Accept invite | Resolve the session account first. In one write transaction check recipient, expiry and invite state, create or resolve the unique family/account membership, and consume the invite. An expired, revoked or wrong-recipient attempt creates neither a membership nor an activity entry revealing private details. |
| Record or grant edit | Resolve owner or authorized joint editor server-side. Compare the submitted revision and write the update and audit event atomically. A viewing grant authorizes only its disclosed fields. Revoking or leaving changes effective access for subsequent requests. |
| Post settlement | Compare the occurrence revision and check an actor- and operation-scoped idempotency key. Commit the settlement and remainder together. On a matching retry return the stored outcome after authorizing the request. Conflicting reuse receives 409. |
| Allocate income | Validate all replacements and available funding inside one write transaction, including other allocations against that income occurrence. Serialize competing writes so accepted assignments cannot exceed eligible funds. An allocation has no cash effect. |
| Select dated rule | Read approved rule version and effective interval for each accrual segment. Enforce the fixed-rate opening rule and floating reset date. Reject overlapping versions. Preserve settled installments and replace only eligible future occurrences for a confirmed lender revision. |
| Read dashboard or forecast | Resolve current scope, select eligible inputs before calculating and deduplicate by canonical instrument ID. Return as-of date, currency, horizon, recorded/projected values, coverage, first gap and visible input references. A missing observation stays null. Show allocation gaps separately from liquidity shortfalls. |
| Deliver export | Bind the request to requesting account and scope. Recheck membership, ownership and item grants immediately before selecting content for download. Refuse stale output or rebuild it from current inputs. Previously downloaded copies are outside server control. |

Place household, inventory, calendar and rule operations behind versioned FastAPI routes and reuse the same scope policy for details, summaries, forecasts and exports. Keep policy lookup and eligible inputs within one consistent read for each response. Use local opaque IDs, integer paise, date-specific valuations and UTC mutation timestamps. Add Alembic revisions after `0001`. Test foreign keys, the old fixture upgrade and a restore without recreating account identities. See the [M1 sequence diagram](architecture-diagram.md#family-report-and-revocation).

### Product Design review of the M1 concepts

Reviewed static PDF pages 1, 2, 3 and 6 from the [existing design pack](FinLife-UI-concepts.pdf). These are design references. Interaction and accessibility checks belong to the M1 test suite.

| PDF step | Implementation behavior | Verification |
| --- | --- | --- |
| Page 6 · First bill | Ask for spendable opening cash and a dated bill. Accept incomplete inputs. Show which input is missing and put “Based on known amounts” beside any partial gap. Keep the draft when the user opens and closes an explanation. | TC-08-01 and TC-02-02 |
| Page 1 · Individual | Keep scope, as-of date and 30/90-day selection visible. Put the first gap and its date before the month-end figure. The chart, table and explanation use the same dated values and labels. | TC-02-07 and TC-08-03 |
| Page 3 · History | Show the dated current value and the two known endpoints of a comparison. Leave missing November empty in the series and show “No record” in the table. | TC-02-06 |
| Page 2 · Family | Separate received funds from promises and the remaining gap. Preview precisely the amount, due date and contributor that the family will see before confirmation. Keep source accounts out of the shared view and accessible text. | TC-02-04, TC-03-04 and TC-10-01 |
| Scope switch and revocation | On switch, hide the prior view and cancel or disregard its outstanding responses. Clear scoped query data on logout, account change and grant loss. Revalidate on focus and drill-down. If permission changes, clear data from chart geometry, tooltips, tables and details and move focus to a meaningful heading or status. | TC-02-03, TC-02-05, TC-02-08, TC-10-02 and TC-12-02 |

## M2 extension contracts

| Capability | Contract and persistence | Required check |
| --- | --- | --- |
| Documents and verified imports · BR-05 | Save each private document against one instrument. Store extraction candidates with evidence and review state. Apply confirmed fields and reconciliation in one transaction. | Retry upload and confirmation without duplicate records. Sharing an instrument leaves the linked document private. |
| Scenarios · BR-06 | Run proposed changes against a dated authorized baseline. Keep scenario inputs and results separate from recorded balances and commitments. | Same inputs reproduce the same comparison. Exiting a scenario leaves the baseline intact. |
| Retrieval, models and advisor · BR-07/13/14 | Scope retrieval to authorized documents and report data. Recheck citation permissions and use explicit consent for hosted models. Use deterministic results for figures. | Declined consent sends no financial inputs. Revoked passages and citations disappear from new answers. |
| Pricing and news · BR-07/15 | Store dated quotes separately from holdings. Match exchange and currency. Fetch with public identifiers and keep manual valuation usable offline. | Show stale or unavailable prices. Headlines leave calculations and lender schedules intact. |
| Support · BR-16 | Keep ticket, requester-visible messages, operator notes and assignment history separate. Scope the queue to authorized operators. Store only a consented sanitized diagnostic reference. | Verify requester, assigned operator, unrelated operator and family admin visibility. Verify retries on ticket creation and audit resolution. |

Start M2 after M1 acceptance and integration. Carry forward all M0 and M1 regression checks. Keep external integrations disabled during offline verification and use synthetic documents, model responses and quotes.

## Decisions to resolve in design review

Confirm account provisioning and recovery, session length, privacy and retention policy for local data, same-day cash ordering and stale thresholds, scope of loan calculations, ownership transfer and sole-admin succession, and which acceptance cases are mandatory for the first milestone. API routes, package structure and SQLite are design proposals until reviewed. Use service boundaries already described here to add background workers, private object storage, hosted models and PostgreSQL when the corresponding upgrade is approved.

## Detailed request and write behavior

### M0 startup and sessions

1. Resolve local paths and validate configuration. Load the database revision before accepting traffic. Report an unhealthy state when persistence is unavailable. Keep the public health payload free of paths and configuration values.
2. Authenticate against the local account store. Create an expiring session after a successful password check. Protected requests resolve the session server-side and reject missing, expired or revoked sessions.
3. Require request forgery protection on authenticated changes. On sign-out, revoke the server session, expire the cookie and clear private client state. A previously copied cookie from the synthetic test session must subsequently receive 401.

### M1 writes, calculation and exports

| Operation | Transaction and conflict behavior |
| --- | --- |
| Settlement | Resolve the occurrence within the caller’s scope, check its version and idempotency key, then record the payment and reconcile the remaining amount in one transaction. A matching retry returns the existing outcome. Reuse of the same key for a different amount receives 409. |
| Sharing and revocation | Update the item grant and record the change together. Recompute family projections from current permissions. A revoked grant must remove the item from aggregate inputs, drill-downs and pending exports. |
| Forecast | Resolve scope and read an internally consistent set of balances, events and rule versions. Fold events into spendable cash by date and keep funding allocations distinct from cash movements. Return unknown balance separately from known zero. |
| Export | Validate scope when creating the export and when opening the download. If eligibility changed after creation, reject delivery of the old content or regenerate it from current inputs. |

### M2 extension behavior under failure

- **Import.** Keep upload validation, extraction review and the confirmed financial write distinct. An extraction retry replaces or resumes the same draft. If the linked instrument changed after review, require a refreshed comparison before confirmation.
- **Scenario and assistant.** A scenario stores assumptions against an authorized revision. Its results never update balances or commitments. Check permission again before retrieval and answer delivery. When consent, evidence or a configured model is unavailable, explain what is missing.
- **Quotes and support.** Keep prior valid quotes with their timestamps when refresh fails. Support creates one ticket per submission key and audits assignment and resolution. Only requester-visible entries appear in the requester timeline.

## Verification traceability

Use the [TDD](../05-test/TDD.md) for fixture values and expected outcomes. Link each implemented product test to its existing case ID in the [tracker](../02-plan/completion-tracker.csv). M0 verification uses the six foundation work items in the [delivery plan](../02-plan/README.md#m0-application-foundation).

## M2 module design

### Implemented M2 contracts

**BR-07.** The [assistant router](../../backend/app/assistant.py) reads a consistent snapshot. Family explanations project only bill labels, dates and contribution totals. The comparison checks ownership, profile, one-time consent and index revision, retrieves fee citations and rechecks access before returning. News reads the bounded local feed before opening a database connection. No assistant tables or ledger writes.

Use [live request examples](../04-develop/m2-api.md) and the service-generated Swagger schema at `/api/openapi.json` for development. The [pilot HLD](HLD.md#implemented-m2-boundaries) and [test cases](../05-test/TDD.md#document-workflow-checks) apply to the following paths. The later proposal uses different storage and job abstractions.

| Revision | Current persistence | Owner and lifecycle |
| --- | --- | --- |
| 0010 | `instrument_document` | Instrument ownership governs file access. Unique instrument and digest. Status is review, confirmed or rejected. Keep link history and original bytes. |
| 0011 | `holding_snapshot` | Save dated units and value per holding alongside valuation. Match ISIN first, then an unlinked exact name and compatible type. |
| 0012 | `model_profile`, `model_consent` | Owner-selected offline profile. Revalidate selected profile and scope for each protected operation. |
| 0013 | `document_passage` | Page sections, unreadable pages and index revision support citations. Invalidate passages on relink and delete with the file. |
| 0014 | `payroll_component` | Tie reviewed components to the one salary event and linked instruments, with digest and approval hash for replay protection. |
| 0015 | `document_plan`, `card_offer` | Plan key is instrument plus digest. Store terms and generated premium event IDs. File deletion clears the document FK. Upsert offers by instrument and name. Both tables cascade on instrument deletion. |
| 0016 | `listing_binding`, `quote_observation` | [Pricing](../../backend/app/pricing.py) checks owner, revision, listing, units and timestamp. Round the decimal product once to hundredths, half up. Retain historical ticks per binding and second. A changed valuation ID or eCAS snapshot pauses publication. |
| 0017 | `support_ticket`, `ticket_event` | [Support router](../../backend/app/support.py) derives the reference from owner and retry key, checks the body digest and serializes transitions. Assignment and role checks precede actions. Internal events are filtered before serialization. Deleting a requester cascades to their thread. Deleting an operator clears assignment and actor references. |

**Request path.** React `Documents.tsx` coordinates `PortfolioImport`, `Payslip`, `DocumentPlan`, `DocumentQuestions` and `CardPlanner`. The [document router](../../backend/app/documents.py) derives identity from the session and checks origin and CSRF on writes. Under `/api/v1/documents` use these operations.

1. **Upload and confirm.** Parse supported files with [statement.py](../../backend/app/statement.py). Ordinary uploads use a digest per instrument. `POST /{document_id}/decision` writes only an approved valuation or dismisses the suggestion. `POST /portfolio` compares the holdings snapshot and reviewed revision. Reject conflicts before writes. `POST /payroll` reconciles the reviewed breakdown and applies one net receipt. Each flow has its own replay checks.
2. **Plan preview.** `POST /{document_id}/plan` takes the target revision and corrected terms. Repeat with `confirm=true` to apply under the write lock. The revision includes link history length, state, instrument revision, valuation ID and instrument plan count. Identical confirmed requests return the saved decision. Stale or conflicting requests return 409. Preview does not reserve a schedule. Reload and review after conflict.
3. **Posting.** [document_plans.py](../../backend/app/document_plans.py) writes the decision, private history and effects atomically. Generate month-anchored dates every 1, 3 or 12 months from first unpaid due date, strictly before inception plus payment months. Payment months cannot exceed coverage. Block active commitments and unrelated or revised future bills. Cancel only untouched managed bills in the replacement window. Paid receipts create a bill and settlement. EMI purchases call [loan_operations](../../backend/app/forecast.py) with price minus deposit and post only the deposit immediately. Existing loan revisions block duplicate financing.
4. **Read models.** `GET /plans` returns owner history. Individual Home and Calendar derive alerts from ISO expiry dates using UTC days. A warranty creates no settlement. Account and family controls continue to govern M1 financial views. BR-06 compares read-only snapshots. BR-13 checks access before retrieval, response and citation delivery. BR-14 supplies local templates.
5. **Card comparison.** `POST /offers/search` verifies one-time permission and matches the public description to a reviewed owned credit card. [card_offers.py](../../backend/app/card_offers.py) calls a fixed HTTPS search host outside the database transaction. An absent key or provider failure returns 503. `GET /offers` and `POST /offers` list and save reviewed terms. `POST /compare` filters active cards by inclusive dates, minimum spend, exact case-insensitive category or All, and EMI permission. Cashback in paise is floor(spend paise × rate per ₹100 ÷ 10,000). Points use complete ₹100 blocks times points per block times redemption paise. Subtract fees after applying the cap, omit non-positive savings, then sort by descending savings and card label. Do not combine offers or debit caps.

### Proposed extension beyond the pilot

This proposal refines the [M2 architecture](HLD.md#m2-architecture). Module and relation names below are proposed. FastAPI owns contracts, policy and transactions. Keep new routers in `backend/app/`, version changes in `backend/alembic/versions/` after revision 0009, and feature views in `frontend/src/`. Use the [design pack](ui-design-pack.md#navigation-and-privacy) and [OpenAPI draft](m2-openapi.yaml) together.

### Proposed shared request and storage rules

1. Derive the actor from the M1 cookie. Check origin and CSRF for writes and protected POSTs. Resolve requested scope, current membership, grants and record versions before loading content. For unavailable private objects return the same 404 as a missing ID. Discard stale in-flight results when the UI changes user, scope or record.
2. Require an idempotency key for durable POST commands. Uniquely constrain actor, command and key. Store a request digest and authorized result reference in the same transaction. Reuse with conflicting input returns 409. Recheck access on replay. Reject a stale revision and show an updated comparison.
3. Use integer paise, exact decimals for units and rates, ISO dates and UTC timestamps. Preserve unknown values and missing evidence. Use the M1 error envelope and request ID. Sanitize audit metadata. No raw text, financial values or credentials in diagnostics.
4. For jobs, persist source revision, type, status, attempt count and lease expiry. Claim atomically, release the connection, process within resource limits and compare source revision and permissions again before committing. Recover expired leases. Deduplicate by source, revision and job type. Stop retries on unsupported content or revoked access.

### Slice contracts and React behavior

| Slice and entry | Proposed records and invariants | Service behavior and visible states |
| --- | --- | --- |
| 1 · Documents from Individual or instrument detail | `document` has an owner, one mandatory instrument FK, private object key, content digest, selected pages and revision. `document_link_history`, `import_candidate` and `import_confirmation` keep evidence and applied changes. | Require an owned instrument or create it first. Validate type, content and size before saving. Stage private bytes, remove abandoned objects, then queue extraction. Filter by instrument and type. Show pending, partial, failed, ready, rejected and confirmed states. |
| 2 · What if? beside Forecast | Ephemeral `scenario_run` contains scope, as-of date, baseline revision, rule versions, horizon and typed overrides. No ledger FK cascade or mutation. | Plot baseline and scenario on a common axis with table alternative. Show first gap, lowest cash, dated difference and missing assumptions. Clear discards overrides. Invalidate results when the input revision changes. |
| 3 · Account → Models | `model_profile` stores owner, adapter ID, model, runtime and secret reference. `model_consent` binds actor, profile revision, purpose, resource scope and revocation. | Add, test with synthetic input, select, disable and remove. Restrict endpoints to reviewed adapters. Never echo keys. Switching profiles invalidates old consent. Decline, expired permission or unavailable model keeps structured results and sends nothing externally. |
| 4 · Ask about this file | `document_passage` unique by document revision, page and section. Record per-page readability and index version. | Constrain retrieval before ranking. Show coverage, conflicts, model and source links. Recheck document rights when opening each citation. Purge passages and cached excerpts on relink or delete. |
| 5 · Investment detail | `listing_binding` records confirmed symbol, exchange and currency. `quote_observation` unique by listing, provider and observation time. | Confirm identity before enabling refresh. Scheduler uses the same validation as manual refresh. Ignore older observations for current value. Show native value, provider, time, age and manual fallback. Unavailable FX yields incomplete INR totals. |
| 6 · Ask from a dashboard or statement, News in Individual | Use scoped snapshot IDs, evidence references and provider-independent results. Dedupe public articles by publisher and canonical URL. Keep personal match reasons out of shared caches. | Label facts, provisional values, estimates and unknowns separately. Use structured comparisons and citations. Filter news by Investments or Liabilities, show source, date and reason. No rate or holding writes. |
| 7 · Account → Help and Support → My Tickets | `ticket`, `ticket_message`, `operator_note`, `ticket_transition` and `notification` have separate access paths. Use a unique submission key and one notification per visible change and recipient. | Requester sees their timeline and next action. Scoped operators triage by priority, status, category and assignment. Internal notes never enter requester payloads. A family role grants no ticket access. |

### Proposed critical sequences

**Statement reconciliation.** Authorize the file and current target before showing candidate fields, page evidence and proposed schedule changes. Match duplicates within owner and target scope, including page selection. Ask about ambiguous matches. Lock the target, compare both reviewed revisions and check the confirmation key. Apply only confirmed fields through M1 valuation and lender revision logic. Commit schedule, audit and receipt together. A failure rolls back all three. A corrected link invalidates the draft and flags prior imports for review without moving posted money. Resolve attachments explicitly before deleting the instrument.

**Scenario horizon.** Copy the dated M1 inputs before applying overrides. Suppress only selected salary occurrences within the interruption interval. Expand recurring expenses using M1 calendar rules. A six-month interruption needs an explicit six-month comparison horizon beyond the M1 30/90-day views. Recompute using the same opening balance and rounding on both sides. Never extrapolate unsupported assumptions. Require a confirmed fee and contractual inputs for prepayment comparisons. Longer retirement, car, deposit-rate, passive-income and debt-free templates remain design extensions pending assumptions and acceptance cases.

**Evidence and consent.** Filter records and passages by actor, purpose and current grants. Validate the selected profile and hosted consent immediately before dispatch. Do not include private funding sources behind family pledges. Recheck permissions before delivery and invalidate the answer if the scope changed. Keep answers read-only and route corrections to import review.

**Tickets.** Start Open. A scoped operator can assign and move to In progress, request information in Waiting for user, resume on reply and record a resolution in Resolved. Closing and reopening require approved policy. A requester may request reopening without assigning themselves privileges. Append an audit row and requester-visible notification transactionally. Preview only a request ID, operation template and status with explicit consent. Route suspected exposure to the incident procedure. Provide separate recovery guidance for signed-out users.

### Migration and rollback

Add schema in dependency order with one Alembic head. Test empty and populated SQLite and PostgreSQL upgrades. Check M1 balances, grants and scheduled event counts before and after. Back up metadata and files at the same revision. Disable new writes, stop workers and drain leases before rollback. Use a compatible prior build or restore the matched checkpoint and replay deletion records. Keep support retention, hosted file retention and model processing disabled outside the synthetic profile until separately approved.

## M3 module design

These proposed contracts extend the existing implementation. The paths and records below are design names for review. The [P0 contract](../04-develop/m3-p0.md#api-and-storage) adds account processing settings and a mandatory preview before any hosted call. Existing manual paths retain their published behavior. Use [ranked M3 stories](../02-plan/m3-user-stories.md#ranked-delivery-backlog) for implementation order.

| Ranks | Proposed module and screen | Request and storage behavior |
| --- | --- | --- |
| 1–4 | Processing settings, hosted preview and evaluation | Persist the chosen processing preference using account-owned settings. Local, hosted and disabled are explicit modes. A hosted preview enumerates provider, purpose, question, included fields and excerpts. Issue a short-lived opaque handle tied to the session, scope, provider profile, source revisions and exact payload. Consume once, recheck scope and profile before sending, and suppress a stale answer before returning it. Record fixture and model/template versions in evaluation logs. Avoid raw prompts, document text and key material in diagnostics. |
| 5–8, 15–16 | Entry drafts and document inbox | Accept existing entry, reviewed payroll, supported bank CSV and, later, mixed-file batches. Return editable rows with source references, missing fields, candidate matches and confidence. Use owner-scoped upload and row fingerprints, canonical amount/date fields and source-account matching. Two eligible matches require explicit selection. Keep pending rows outside ledger totals. Confirm using preview revision plus idempotency key within the same transaction as financial writes. Preserve original evidence and prior values. |
| 9–10, 31 | Ledger explanations and chat | Build a deterministic dated change breakdown from authorized balances, cash entries and forecast inputs. Include any unexplained difference explicitly. Attach row, date or page references. Keep follow-up context tied to the current session and exact scope. Clear it on scope change. Family chat uses a distinct allowlist of shared facts after its access-control gate. |
| 11–14, 21–22 | Reserve, weekly review and health indicators | Compute reserve from eligible liquid money and essential expenses, with a missing-input state for incomplete or zero denominators. Generate dated findings from forecast, confirmed maturities, subscriptions and warranty facts. Return source references and assumptions. Snooze only the matching finding revision. A confirmed change can produce a new revision. Hide amounts in notification previews by default. |
| 13, 20, 23–27, 35 | Purchase, loan, insurance and scenario calculations | Reuse the dated forecast and versioned rules. Overlay events on the same baseline for every alternative. Keep rewards separate from payments and coverage dates separate from premium schedules. Record quote dates, fees, assumptions, rule version and missing inputs. Withhold ranking when a material input is unknown. Later purchase conversion requires an explicit confirmation and atomically links the asset, down payment, financed balance and warranty. |
| 17–19, 28 | Family goals, reports and exports | Share computed metrics through existing grant checks. Track received and pledged amounts separately, with joint holdings deduplicated by stable ID. Build accessible chart and table outputs from the same calculation. Bind each export preview to identity, report filters, scope and grant revisions. Recheck at download and require a new preview if scope changed. |
| 29–30, 32–34, 36–38 | Education, optional extraction, tax, voice and emergency preparation | Default education to labelled examples. Keep protected-file passwords transient, bound extraction resources and present unreadable pages for review. Tax inputs include financial year, rule version, proof links and missing evidence. Voice produces a transcript draft with explicit amount and frequency confirmation. Keep emergency details owner-only until a separate scoped grant is approved. Revocation removes future access. |

### Critical sequences

The [P1 contracts](../04-develop/m3-p1.md#api-and-tests) use a transaction savepoint for entry previews and account-scoped reference fingerprints for bank rows. Bank evidence and payroll components point to the same cash event. Weekly review and purchase comparison share a 366-day forecast fingerprint.

1. **Import and reconcile.** Parse and validate a linked source. Normalize amounts and dates. Stage the suggested event and evidence. Compare source/account/date/amount against current candidates. Confirm only the chosen match or reviewed new event. Use one transaction to preserve lineage and prevent duplicate receipts under retries. If data or permissions changed, return a conflict and refresh the review.
2. **Ask using approved context.** Resolve session, scope and approved profile server-side. Assemble the smallest relevant evidence set, freeze its revisions for the preview, then request explicit approval. A local answer makes no host call. A hosted answer receives the approved payload once. Recheck access before returning citations. A change to source, provider or scope invalidates the preview.
3. **Compare from a weekly finding.** Open the referenced forecast baseline with its as-of date, reserve and missing inputs. Apply alternative-only events. Return cash dates, peak or first reserve breach, cost and uncertainty. Discard removes the scenario draft while leaving the baseline and scheduled debits intact.
4. **Generate a report for export.** Calculate from the scoped ledger and present a preview with scope and assumptions. Validate current grants before serving the resulting file. A revoked grant clears a stale preview and blocks its download.

### Cross-cutting implementation conditions

Use existing money units and date conventions. Make journals and provenance refer to existing source IDs and revisions. Prefer additive columns or owner-scoped tables and test upgrade from the current release plus restoration from a backup. Include drafts and derived artifacts in approved retention rules. Keep credentials protected under the existing encryption-key configuration. Maintain keyboard focus after dialogs, announce validation errors, show labels and numeric units, and provide table equivalents for charts. Confirm schema names, timeouts, file limits, job execution and retention before accepting implementation.

See [planned M3 tests](../05-test/TDD.md#m3-acceptance-test-matrix) for compatibility, access-control and transaction checks.

### [M3 P2](../04-develop/m3-p2.md) contracts

POST /api/v1/documents/classify reads one file per call. Under /api/v1/planning, GET /report rechecks scope and hashes the session, scope and current projection before download. Rebuild on 409. GET /review lists policy periods and duplicate candidates. POST /snooze checks the current revision under a write lock. POST /simulate reads a consistent snapshot.

### [M3 P3 local evaluation](../04-develop/m3-p3.md)

Under /api/v1, POST documents/scan-preview runs one bounded worker. POST planning/range-preview takes whole rupees and annual basis points. POST planning/tax-preview reconciles annual values, checks owner evidence and withholds results on missing inputs. GET planning/emergency returns owner checks and incoming instructions. POST planning/emergency replaces a check and its optional recipient atomically. Revision 0024 keeps emergency_check in private snapshots and excludes instruction_grant from restores.
