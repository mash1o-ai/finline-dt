# FinLife high-level design

**Status:** Frozen baseline dated 15 December 2026 with M1 design detail dated 16 December 2026 and [M2 pilot and target architecture](#m2-architecture) updated 23 December 2026.

**Baseline:** [BRD v0.6](../01-requirements-gathering/BRD.md) and [completion tracker](../02-plan/completion-tracker.csv). This design supports the frozen requirements. The release subset, capacity and dates are planning decisions.

## Architecture

See the [architecture diagrams](architecture-diagram.md) for the local runtime boundary and the optional Milestone 2 data flows.

See the [Foundation low-level design](foundation-lld.md) for M0 and M1 contracts and M2 implementation boundaries.

The Foundation frontend uses a responsive React shell with distinct Individual and Family contexts, shared components, and a typed API client. The [logging and diagnostics design](foundation-lld.md#logging-and-diagnostics) defines user-visible activity, operator logs and auditable permission changes.

Use a React and TypeScript frontend built with Vite and a FastAPI backend. Organize the backend into domain modules inside one initially deployed process. Serve the built UI and versioned API from one origin for the local run, with a development proxy for Vite. Store data locally in SQLite through SQLAlchemy and manage schema changes with Alembic. Bind the local POC to loopback by default. After setup, core workflows and test fixtures run offline with no service fees.

```mermaid
flowchart LR
    UI["React dashboards and workflows"] --> API["FastAPI /api/v1"]
    API --> Access["Local sessions and authorization"]
    API --> Domain["Financial records and family planning"]
    Domain --> Access
    Domain --> Calc["Deterministic calculations and forecasts"]
    Access --> DB[("SQLite")]
    Domain --> DB
    API -. Milestone 2 .-> Analysis["Documents, simulations and advisor"]
    Analysis --> Access
    Analysis --> Calc
    Analysis --> Storage["Private files and authorized retrieval"]
    Analysis -. Opt-in .-> Providers["Model, news and quote adapters"]
```

## M1 architecture and delivery decisions

M1 runs on `phase-1-personal-family-planning` from the signed-off M0 baseline. The deployment retains the loopback, same-origin React/FastAPI application and local SQLite. The optional local Compose setup serves the UI through Nginx and proxies the same API. SQLAlchemy and Alembic own schema evolution. M1 introduces domain boundaries within the existing backend process. See the [M1 component and revocation diagrams](architecture-diagram.md#milestone-1-local-application).

| M1 slice | Component responsibility and upstream dependency |
| --- | --- |
| 1 · BR-12, BR-09 | Resolve M0 session identity and enforce active membership. Account-bound invitations establish family access before any shared read. |
| 2 · BR-01, BR-10 | Store owner-scoped instruments and observations. An item grant controls the fields that may enter family views. |
| 3 · BR-04, BR-03 | Materialize dated occurrences from commitments. Reconcile settlements once and enforce shared capacity when allocating income. |
| 4 · BR-08 | Build deterministic cash projections from authorized dated balances, remaining occurrences and reviewed rule versions. Keep projected liquidity, unassigned funding and incomplete coverage distinct. |
| 5 · BR-02 | Publish Individual history, current balances and forecasts, with investment and liability drill-down. Reuse calculation results across the chart, table and explanation. |
| 6 · BR-11, BR-09, BR-03 | Resolve joint ownership to one instrument and track payer and contribution independently. Share the promise details required for planning while keeping its source private. |
| 7 · BR-02, BR-10, BR-12 | Assemble Family outputs after filtering inputs. Apply current permissions to history and exports. Verify revocation and account lifecycle against every surface. |

The user starts in Individual. The Family switch appears for active members. Group membership and ownership are independent. Viewing a shared item does not authorize spending, editing or access to its source. Apply permissions before aggregation so counts, totals, chart points and exported rows all follow the same policy. Any persisted export is private and needs a fresh access check before download.

The forecast and net worth are different read models. Spendable cash uses eligible opening cash and dated receipts and payments. Net worth uses dated assets and liabilities with explicit coverage. Use the same dated input snapshot and policy versions when a dashboard requests a chart and its supporting explanation. Forecasts are reproducible from inputs, dates, rules and rounding. An absent rate or balance remains unknown.

M1 acceptance requires the [seven slices](../04-develop/m1-implementation-plan.md#build-order), the [M1 regression matrix](../05-test/TDD.md#m1-personal-and-family-regression) and the signed-off M0 checks. External financial data, AI, ingestion and background provider work belong to later milestones.

## Component boundaries and traceability

| Component | Responsibility | BRD |
| --- | --- | --- |
| Identity and permissions | Local sign-in, session lifecycle, account-bound invitations, family membership, sharing, export and deletion. | BR-09, BR-10, BR-11, BR-12 |
| Financial inventory and dated activity | Instrument records, valuations, income, contributions, liabilities, obligations, occurrences, and recorded payments or receipts. | BR-01, BR-03, BR-04 |
| Financial calculation module | Rules by effective date, cash flow reconciliation, allocation, baseline forecast, and isolated what-if scenarios. | BR-03, BR-06, BR-08 |
| Dashboard reporting | Individual and family read models, 30- and 90-day forecasts, and chart series with equal drill-down permissions. React displays backend-computed results and accessible chart summaries. | BR-02, BR-08 through BR-11 |
| Documents and analysis | Instrument-linked file storage, extraction review, scoped retrieval and citations. | BR-05, BR-13 |
| Advisor and external providers | Configurable models, read-only explanation, personal news and optional market quote refresh. | BR-07, BR-14, BR-15 |

Use explicit application operations for saving an instrument, recording a payment, accepting an invite, and changing sharing. Keep ORM objects and provider response formats out of the API contract. Generate an OpenAPI contract from FastAPI. Represent missing information explicitly and return stable errors for invalid inputs, stale writes and unavailable integrations.

## Financial data and forecasting

- Represent users, memberships, invitations, records, and item grants with stable IDs. A jointly held asset or liability has one canonical group record and can have multiple links to members. Track who may edit it independently from who pays a bill.
- Separate dated valuations from cash occurrences and actual receipts or payments. Reconcile an expected occurrence with recorded activity so an event already reflected in opening cash does not reappear as an outflow. Use transactions for changes that must succeed together, including invite acceptance and payment reconciliation.
- Store INR amounts as integer paise and compute with Python Decimal where rates or prorating require it. Keep rates, quote currencies, date precision, rounding policy and provenance explicit. Preserve unknown values. Foreign prices require an eligible dated conversion to enter INR totals.
- Evaluate forecasting over a dated input snapshot using the [effective-dated rule catalog](../01-requirements-gathering/calculation-rules.md). Persist the calculation version, rule references and input date for results that need audit or replay. Keep expected, recorded and simulated values distinct. Scenario inputs branch from a baseline without changing it.
- Build the family forecast only from eligible shared records, explicit contributions and funds designated for group spending. Authorize inputs before calculating any totals. Dashboards, drill-downs and exports should reflect the same snapshot and access rules.

## Security and local operation

See the [security design](security-design.md) for the offline and public deployment boundaries, onboarding and recovery, access isolation, storage controls and launch checks.

- Store salted password hashes using a maintained password-hashing library. Use expiring, revocable server-side sessions with HTTP-only cookies, request forgery protection for state changes and throttled login. Require HTTPS and secure cookies in hosted deployments. Use synthetic records for the offline POC and agree the at-rest protection and recovery mechanism before using real financial data.
- Enforce ownership and current membership in the backend on reads and writes, including aggregates, chart series, exports and file access. Cache outputs only within their authorized scope and invalidate them after sharing changes. Reject stale edits to jointly managed items and preserve audit history.
- In Milestone 2, store documents outside the public UI directory and attach each saved file to one instrument. Protect file derivatives such as extracted text, chunks and citations through the same access checks. Keep confirmed field changes separate from extraction and model output.
- Keep integrations disabled for the default offline run. Validate hosted destinations and use scoped, opt-in data sharing before external AI processing. Keep model credentials and financial payloads out of logs. Fetch market quotes using public listing identifiers and retain dated manual or last-known valuations when offline.
- Keep local storage paths configurable. Document backup and restore for the database and associated files. Verify a restore before depending on it.

## Upgrade path

| When needed | Upgrade | Design choice now |
| --- | --- | --- |
| Hosted use or significant concurrent writes | PostgreSQL through the same persistence layer | Use migrations and portable schema types. Before cutover, rehearse a data copy and reconcile IDs, balances, memberships and access decisions. |
| More file volume or separate storage | Private object storage | Keep instrument links and ownership in the database. Use a storage interface with opaque file IDs and permission checks before delivery. |
| Long-running OCR, indexing or quote refresh | Separate background workers | Model work as identifiable jobs with safe retries and observable status. Keep committed financial updates behind review or verified data rules. |
| Better retrieval over a growing collection | Add semantic or hybrid retrieval | Keep authorization and citation references independent of the search implementation. Rebuild derived indexes from authorized document records. |
| Additional AI, market or news providers | Add adapters | Normalize inputs and outputs behind the relevant service and exercise each adapter with offline fixtures. Keep the calculation engine independent of providers. |
| Mobile or other clients | Reuse the versioned API | Keep financial calculations and permission decisions server-side. Define compatible API evolution before releasing another client. |

## Delivery and verification

Follow the [delivery plan](../02-plan/README.md#branch-milestones-and-completion-tracker). Each milestone inherits the prior milestone’s passing checks. Record the accepted commit and test results before integrating it into the next milestone branch.

| Milestone | Architecture delivered | Handoff evidence |
| --- | --- | --- |
| M0 · Application foundation | Same-origin React and FastAPI, local sessions and owner checks with synthetic data, SQLite migrations and restore, sanitized diagnostics and CI. Use the proposed `phase-0-foundation` branch after design and implementation approval. | Run offline after setup. Prove access isolation with two accounts, session revocation, migration and restore, and a browser smoke test. Integrate the accepted baseline into M1. |
| M1 · Personal and family planning | Add inventory, commitments, allocation, effective-dated calculations, dashboards, family grants and account controls on `phase-1-personal-family-planning`. Apply access rules before calculating totals, forecasts and exports. | Verify arithmetic, missing inputs, individual and family flows, and sharing revocation across views. Integrate the accepted M1 baseline into M2. |
| M2 · Imports, simulations, assistant and support | Extend the approved services on `phase-2-intelligence` with verified imports, scenarios, authorized retrieval and model adapters, optional quotes and news, and a separately scoped support queue. | Verify confirmation before import writes, scenario isolation, citation access and model consent, stale quotes, and requester and operator isolation. Run full regression and review rollback evidence. |

Use pytest for calculation, migration and API tests and Playwright for browser flows. Register acceptance test evidence in the tracker and run the repository validation gate. Keep the 1 January 2027 target subject to capacity review. Confirm product assumptions and provider terms before enabling affected workflows.

## Runtime and trust boundaries

The local browser connects to FastAPI on the loopback interface. FastAPI serves the bundled UI, validates sessions and enforces authorization before querying the database. The UI displays server-calculated results. Keep SQLite, backups and any M2 documents outside served directories. The local installation needs internet access to obtain dependencies during setup. The installed build and its acceptance flows run with outbound networking disabled.

| Boundary | Design and failure behavior |
| --- | --- |
| Browser to API | Use same-origin requests and server-side sessions. Reject expired sessions and unauthorized scope changes. On logout, account switch or access loss, clear the corresponding client cache. |
| API to persistence | Apply owner and membership filters before reading or aggregating rows. Use transactions for changes that affect multiple records. A migration failure prevents the new version from serving requests. Preserve the database for recovery. |
| Product services to calculations | Pass authorized, dated inputs and effective rule versions into deterministic calculations. Return the input coverage, amount, rule version and explanation from the same calculation. Missing inputs produce an incomplete result with the known values. |
| M2 providers | Keep provider access behind replaceable adapters. Market providers receive public symbols. Hosted model calls require explicit consent and authorized context. Disabled or failed adapters leave manual workflows available. |
| M2 support | Ticket access follows requester and operator permissions. Operator notes and assignments have separate visibility. A ticket reference confers no access to the financial record. |

## Data ownership and lifecycle

M0 establishes one owner per synthetic record and demonstrates that an account cannot read another account’s record. M1 adds personal instruments and family records. Group visibility, eligibility to fund a bill, and authority to edit are separate decisions. Evaluate current eligibility when calculating a result and again when delivering a generated artifact. In M2, extend the same controls to document passages, scenarios and assistant citations.

A published forecast is reproducible from its authorized input revision, as-of date, horizon and rule versions while those inputs are retained. Replay never grants access. Keep financial inputs out of operational logs and put security-relevant changes in an audit trail under the applicable retention policy.

## Upgrade, recovery and release

- **M0.** Verify cold start from an empty database, then back up and restore a seeded database. Run migrations before opening the application. On failure, stop the upgrade, preserve the failed snapshot for diagnosis and restore from a verified backup if needed.
- **M1.** Exercise migrations from the accepted M0 baseline. Verify identities, ownership and session behavior after upgrade. Reconcile forecast, calendar and export results before accepting the milestone.
- **M2.** Verify migrations from accepted M1 data and exercise missing providers, queued extraction retries and disabled integrations. Roll back only to a version compatible with the current schema, or restore the matched backup and document its recovery point.
- **Hosted deployment.** Review PostgreSQL migration, backup recovery, encryption, secret management and operating ownership separately before approval. See the [database design](database-design.md) and [CI/CD plan](../06-deliver/ci-cd-devops.md).

Use the [test design](../05-test/TDD.md) to connect these design decisions to test levels, fixtures and milestone acceptance evidence.

## M2 architecture

### Implemented M2 boundaries

**Slice 7 · 24 December 2026.** Account and data opens [Help and Support](../04-develop/m2-api.md#slice-7--help-and-support). The support router uses the session and a separate operator allowlist. It stores conversations and unread state locally. Only explicitly selected, sanitized request metadata crosses the diagnostic boundary. No operator access to financial records follows from assignment.

**Slice 6 · 24 December 2026.** [Guided questions](../04-develop/m2-api.md#slice-6--guided-assistant) reuse the authorized personal forecast or family report. Loan comparisons combine the personal forecast with one owned document. News matching stays local and never feeds the calculation engine.

**Slice 5 · 24 December 2026.** React requests owner-scoped price checks. FastAPI matches operator-supplied quotes locally and writes the observation and M1 valuation together. Shared dashboards receive authorized values only. External market providers remain proposed. See [pricing](../04-develop/m2-api.md#stock-and-reit-pricing).

**Local pilot · 23 December 2026 · through e42bb8f.** [Stories](../02-plan/m2-user-stories.md) for slices 1–4 have local implementations under verification. The [live API guide](../04-develop/m2-api.md) and [LLD](foundation-lld.md#implemented-m2-contracts) describe what ships in this branch. The architecture below the pilot diagram remains the target for later hardening and slices 5–7.

```mermaid
flowchart LR
    Web[React via Nginx] --> Auth[FastAPI session and ownership]
    Auth --> Review[Documents and review]
    Review --> Parse[Bounded local parser]
    Parse --> Review
    Review --> DB[(Private files and passages in application DB)]
    Review -->|Explicit confirmation| Post[Transactional posting]
    Post --> Core[(M1 inventory, valuations and cash events)]
    Post --> Plans[(Private plans and components)]
    Core --> Views[Dashboard, Calendar, Loans and Forecast]
    Plans -->|Warranty dates| Personal[Personal Home and Calendar]
    Auth -->|One owned file| QA[Offline profile and cited answers]
    DB --> QA
    Core -->|Read-only snapshot| Sim[Six-month personal comparison]
    Auth --> Sim
    Auth --> Offers[Card planner and verified terms]
    Offers -.->|One-time public name query| Search[Optional Brave Search]
    Offers -->|Local comparison only| Estimate[Ranked net savings]
```

- **Data and ownership.** Logical stores share the application database. Originals, passages, payroll components, plan details and offers stay private even when the owner shares financial results. Ordinary uploads save a file before confirmation. Portfolio and new payroll previews retain no original until approval.
- **Calculations.** M1 remains authoritative for cash activity, loan amortization and dated totals. A confirmation publishes new financial facts. A comparison, citation, search result or reminder cannot mutate the ledger. The UI reloads affected data on navigation and signals changes to open tabs.
- **Outbound traffic.** No hosted model processes private records. In-app web discovery requires a server key and explicit approval of the public card description. The Google fallback opens a user-selected external link. Provider results are leads only. Manual terms and comparisons work offline. Disable the search key to disable the server integration.
- **Operations.** The pilot extracts synchronously in a bounded subprocess. Backups contain sensitive originals and confirmed effects. Verify restore, deletion replay, concurrency and provider safeguards before hosted use.

### Target architecture

**Proposed extension · 22 December 2026.** Preserve the frozen M0/M1 core. The [implementation sequence](../04-develop/m2-implementation-plan.md) extends the modular FastAPI application with private storage and bounded work queues. React renders reviewed data. All decisions on ownership, money and permitted context stay in the backend.

```mermaid
flowchart LR
    UI[React behind Nginx] --> API[FastAPI session and policy checks]
    API --> Imports[Documents and import review]
    Imports --> Files[(Private files)]
    Imports --> Jobs[Local extraction and indexing jobs]
    Jobs --> Index[(Scoped passages and candidates)]
    Imports -->|Confirmed diff only| Core[M1 records and calculation engine]
    API --> Sim[What if comparison]
    Core -->|Dated scoped snapshot| Sim
    API --> Advisor[Read-only assistant]
    Sim --> Advisor
    Core -->|Filtered facts| Advisor
    Index -->|Authorized passages| Advisor
    Advisor --> Consent[Profile and scope consent]
    Consent --> Local[Local adapter]
    Consent -. explicit opt-in .-> Hosted[Hosted adapter]
    API --> Markets[Listing and news matching]
    Markets -. public identifiers only .-> Feeds[Optional market providers]
    Markets --> Quotes[(Dated prices and articles)]
    Quotes -->|Eligible quote only| Core
    API --> Support[Requester and operator policies]
    Support --> Tickets[(Tickets and audit history)]
```

### Target ownership and failure boundaries

- **BR-05 and BR-13.** The private file store is outside Nginx and the served frontend. Database rows hold opaque references. A local worker leases committed jobs and writes candidates or passages only. Financial mutation is reserved for the explicit confirmation service. Revocation takes effect before asynchronous cleanup.
- **BR-06 and BR-07.** The scenario service runs the same versioned calculation engine against an immutable, permission-filtered input set. It cannot post ledger movements. The assistant receives dated results and evidence identifiers. Text from users, files and news has no authority to invoke writes.
- **BR-14.** Run with no model by default. A local adapter can be selected per user. Hosted processing requires an approved provider, scope and current consent before dispatch. Revalidate scope before rendering answers. A timeout cannot trigger a different provider.
- **BR-15 and BR-07.** Market adapters receive public identifiers. Matching and personalization stay inside FinLife. Price observations enter valuation through an explicit selection rule. Headlines never enter financial calculations.
- **BR-16.** A separate support policy controls the operator queue. Only a confirmed, sanitized request reference crosses from diagnostics. No support role implies inventory, family or document access.

### Target deployment and recovery

Keep a single application and local durable job table for the offline SQLite POC. Use one writer and short transactions. PostgreSQL workers can lease disjoint jobs after concurrency testing. Never hold a transaction across parsing or network I/O. Queue age, failure counts, provider latency and stale quote counts can be recorded without names, prompts or file content. Disable each adapter independently and preserve M1 manual workflows. Restore database and private objects from a matched checkpoint, replay deletions and rebuild indexes from authorized files before reopening reads. See the [M2 module design](foundation-lld.md#m2-module-design).

## M3 architecture

M3 is an additive design proposal for the [ranked financial guidance backlog](../02-plan/m3-user-stories.md#ranked-delivery-backlog). M0, M1, and M2 above remain the compatibility baseline. The implementation prerequisite is an M2 exit review covering pending tracker evidence, the hosted-deletion exception, and Docker startup and sign-in verification. The [P1 demo](../04-develop/m3-p1.md) adds owner-scoped review and comparison endpoints over the loan, payroll, document and forecast services. [P0 controls](../04-develop/m3-p0.md) gate both offline inference and hosted disclosure at the API. M2 exit checks remain open for release.

### System boundaries

React continues to use FastAPI on the same origin. The existing session, ownership checks, and family grants govern every view, preview, and mutation. The ledger, dated valuations, and effective-dated schedules remain authoritative for money. The M2 repository remains authoritative for documents and citations. The local document index and protected hosted model settings are reused. A provider may help extract or explain evidence, while deterministic backend services produce amounts, schedules, reports, and projections. Providers receive only approved context and have no write tools.

```mermaid
flowchart LR
    UI["React entry, review, chat and planning"]
    API["FastAPI sessions and scope checks"]
    Draft["Import, draft and reconciliation"]
    Finance["Ledger, reports and scenario calculations"]
    Evidence["Scoped financial and document evidence"]
    Consent["Per-request preview and consent"]
    Provider["Configured external model"]
    Store[("Existing SQL database and document repository")]
    UI --> API
    API --> Draft
    API --> Finance
    API --> Evidence
    Draft -->|"Confirmed changes only"| Finance
    Draft --> Store
    Finance --> Store
    Evidence --> Finance
    Evidence --> Store
    Evidence --> Consent
    Consent -->|"Approved snapshot only"| Provider
```

### Delivery architecture

| Priority | Ranks | Extension | Compatibility boundary |
| --- | --- | --- | --- |
| P0 | 1–4 | Processing choices, exact disclosure preview, model evaluation and accessible interactions | Manual and offline operation, existing session controls and M2 consent remain available. Each later slice applies the same privacy and accessibility tests. |
| P1 | 5–14 | Reviewed drafts, bank and payroll reconciliation, cited chat, weekly review and reserve-aware purchases | Reuse M1 ledger and M2 imports. A draft, match, chat answer or comparison cannot change a balance. Confirmation uses the existing authorized write paths. |
| P2 | 15–30 | Mixed intake, family-safe reports, purchase conversion, alerts, health indicators, policy and loan comparisons, combined scenarios and education | Preserve M1 family grants and M2 support, pricing and scenarios. Joint balances count once. Scenario changes stay isolated from live schedules until a separately reviewed action. |
| P3 | 31–38 | Family chat, protected files and OCR, tax, longer projections, voice and emergency sharing | Approve each extension independently. Tax requires reviewed year-specific rules. Document and voice limits, provider terms and emergency-sharing retention require design approval before implementation. |

### Release and failure behavior

- Generate an owner-only or family-scoped projection per request. Household access includes authorized shared contributions and balances. It excludes a contributor’s private source records. Refresh permissions before releasing a chat response or export.
- Use one baseline revision and as-of date for each comparison. Report gaps, stale inputs, uncertain matches and estimate ranges explicitly. User cancellation, provider failure and stale previews leave ledger state intact.
- Extend storage additively through Alembic. Keep SQLite and PostgreSQL supported wherever the current milestone supports them. Keep the Nginx, FastAPI and database deployment boundary and the existing localhost launcher. Introduce background processing only where batch size or runtime requires it, with independent worker limits.
- Demonstrate the first release using synthetic payslip, bank credit and purchase evidence, then repeat under two household accounts. Require baseline M0–M2 regression results along with M3 cases before rollout.

See the [M3 module design](foundation-lld.md#m3-module-design) and [ranked acceptance matrix](../05-test/TDD.md#m3-acceptance-test-matrix).

### [M3 P2](../04-develop/m3-p2.md) architecture

Local classification feeds the existing document confirmation workflow. Reports reuse personal dashboard and family grant projections. Simulations overlay events on the baseline forecast without writing to the ledger.

### [M3 P3 local evaluation](../04-develop/m3-p3.md)

Chat unmounts private state on scope changes. Family responses use two reads of the existing grant-filtered report. A separate local PDF worker accepts transient credentials. On-device dictation feeds the reviewed entry flow. Tax and long-term projections have no ledger writes. Emergency sharing uses independent, per-instrument text permissions.
