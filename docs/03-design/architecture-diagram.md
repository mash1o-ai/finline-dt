# FinLife application architecture

See the [M2 architecture diagram](HLD.md#m2-architecture) for document storage, scenarios, model consent, news, pricing and support boundaries.

**Status:** Proposed for planning. See the [high-level design](HLD.md) for component responsibilities and upgrade criteria.

## Milestone 1 local application

```mermaid
flowchart LR
    User["Individual or family member"]
    subgraph Local["Local computer · offline after setup"]
        UI["React + TypeScript<br/>Individual and Family views"]
        Edge["Same origin<br/>FastAPI static serving or local Nginx proxy"]
        subgraph App["FastAPI backend · /api/v1"]
            API["Typed routes and response schemas"]
            Policy["Session, membership and item policy"]
            Write["Inventory, calendar, allocation and family writes"]
            Read["Authorized dashboard and export inputs"]
            Engine["Deterministic forecast and dated rule selection"]
        end
        Data[("SQLite<br/>Accounts, grants, financial events, rules, audit")]
        Migration["Alembic · upgrade from 0001"]
        Log["Sanitized diagnostics"]
    end
    User <--> UI
    UI <--> Edge
    Edge <--> API
    API --> Policy
    Policy -->|Authorized writes| Write
    Policy -->|Scope-limited reads| Read
    Policy -->|Current identity and grants| Data
    Write -->|Transactional updates| Data
    Read -->|Eligible records only| Data
    Read -->|Authorized snapshot and versions| Engine
    Engine -->|Computed amounts and coverage| Read
    Read -->|Chart, table, explanation or export| API
    Migration --> Data
    API --> Log
```

The browser sends a scope selection. The backend resolves effective access and selects eligible records before computing any totals. The calculation engine receives only authorized input, and reports use its results across chart, table and explanation.

## Family report and revocation

```mermaid
sequenceDiagram
    actor Owner
    actor Member
    participant UI as React
    participant API as FastAPI scope policy
    participant DB as SQLite
    participant Calc as Forecast and aggregation
    Member->>UI: Open Family Dashboard
    UI->>API: Request family report
    API->>DB: Read active membership, grants and eligible rows
    API->>Calc: Calculate from authorized snapshot
    Calc-->>API: Return computed results
    API-->>UI: Deliver scoped totals, series and details
    Owner->>API: Revoke item grant
    API->>DB: Commit revocation and audit event
    Member->>UI: Refresh, refocus or request export
    UI->>API: Revalidate scope and request results
    API->>DB: Recheck membership and current grants
    alt Access to family remains
        API->>Calc: Recompute with revoked item excluded
        API-->>UI: Replace scoped results and reject or regenerate stale export
    else Family access ended
        API-->>UI: Reject access
    end
    UI-->>Member: Discard stale rows and earlier scope responses
```

The sequence applies on revalidation. M1 does not require a remote push service to invalidate an unattended tab.

## Milestone 2 and future integration points

```mermaid
flowchart LR
    User["Authenticated user"] --> API["FastAPI service modules"]
    API --> Auth["Current record and document permissions"]
    Auth --> Docs["Instrument-linked uploads"]
    Docs --> Files[("Private file storage")]
    Docs --> Extract["Text extraction and indexing"]
    Extract --> Review["User review of proposed field updates"]
    Review -->|Accepted changes| Ledger["Financial inventory"]
    Extract --> Index[("Document passages and page references")]
    Auth --> Advisor["Read-only advisor"]
    Index -->|Authorized passages only| Advisor
    Auth --> Scenario["Deterministic forecasts and scenarios"]
    Scenario -->|Calculated figures| Advisor
    Advisor --> Models["Configured model adapter"]
    Models --> Local["Local model runtime"]
    Models -. "Authorized scope and consent" .-> Hosted["Optional hosted AI"]
    API -. "Public identifiers only" .-> Market["Optional market quote and news adapters"]
```

**Upgrade points:** Move SQLite data to PostgreSQL when hosting or concurrency warrants it. Move private files to object storage through the same storage interface. Run extraction and quote refresh in separate workers when workload warrants it. All require design and validation before rollout.
