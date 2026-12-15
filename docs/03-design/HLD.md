# FinLife high-level design

**Status:** Proposed for review during 02 Plan · 13 December 2026

**Baseline:** [BRD v0.6](../01-requirements-gathering/BRD.md) and [completion tracker](../02-plan/completion-tracker.csv). This design supports the frozen requirements. The release subset, capacity and dates are planning decisions.

## Architecture

See the [architecture diagrams](architecture-diagram.md) for the local runtime boundary and the optional Milestone 2 data flows.

See the [Foundation low-level design](foundation-lld.md) for M0 and M1 contracts and proposed M2 extensions.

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
| M1 · Personal and family planning | Add inventory, commitments, allocation, effective-dated calculations, dashboards, family grants and account controls on `phase-1-foundation`. Apply access rules before calculating totals, forecasts and exports. | Verify arithmetic, missing inputs, individual and family flows, and sharing revocation across views. Integrate the accepted M1 baseline into M2. |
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
