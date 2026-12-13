# FinLife application architecture

**Status:** Proposed for planning. See the [high-level design](HLD.md) for component responsibilities and upgrade criteria.

## Milestone 1 local application

```mermaid
flowchart TB
    Person["Individual user or family member"]
    subgraph Device["Local computer · offline after setup"]
        UI["Browser · React and TypeScript<br/>Dashboards and Diagnostics"]
        subgraph Backend["FastAPI · one backend process"]
            API["Same-origin API · /api/v1"]
            Access["Local sessions · membership · item permissions"]
            Records["Financial inventory · payments · family contributions"]
            Forecast["Python calculation engine<br/>Forecasts · effective-dated rules"]
            Report["Dashboard figures · charts · exports"]
            Activity["Authorized user activity"]
        end
        DB[("SQLite<br/>Records · permissions · rule versions · audit history")]
        Logs["Local operator logs"]
    end

    Person --> UI
    UI <-->|Requests and results| API
    API --> Access
    Access -->|Authorized requests only| Records
    Access -->|Authorized queries only| Report
    Access -->|Own activity only| Activity
    Activity --> DB
    API -->|Sanitized request events| Logs
    Access -->|Read membership and sharing| DB
    Records -->|Read and write eligible records| DB
    Report -->|Request eligible inputs| Records
    Report -->|Calculate using eligible inputs| Forecast
    DB -->|Versioned rules| Forecast
```

Family reporting filters records before calculating totals, charts or forecasts. The calculation engine uses the applicable rule versions and the same dated inputs across dashboard and export views.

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
