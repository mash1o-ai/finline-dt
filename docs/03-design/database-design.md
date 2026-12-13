# FinLife database design

**Status:** Proposed for review · 13 December 2026

**References:** [M0 plan](../02-plan/README.md#m0-application-foundation), [Foundation LLD](foundation-lld.md), [security design](security-design.md), and [calculation rules](../01-requirements-gathering/calculation-rules.md).

## Database choice and scope

Use SQLite for M0 and the offline POC. Use SQLAlchemy for persistence and Alembic for ordered, repeatable migrations. PostgreSQL is the proposed hosted database. Keep the logical schema and application behavior portable. Evaluate PostgreSQL-specific constraints, row-level security and indexing in hosted design and test them on PostgreSQL before launch.

M0 creates the minimum schema for local accounts, sessions, ownership checks, request diagnostics and a synthetic record that proves data isolation. M1 adds the financial and family model. M2 adds documents, retrieval and optional integrations. Create tables as their milestone needs them.

## Logical data model

```mermaid
erDiagram
    USER ||--o{ SESSION : starts
    USER ||--o{ MEMBERSHIP : holds
    FAMILY ||--o{ MEMBERSHIP : contains
    FAMILY ||--o{ INVITATION : issues
    USER o|--o{ INSTRUMENT : owns
    FAMILY o|--o{ INSTRUMENT : owns
    FAMILY ||--o{ ITEM_GRANT : receives
    INSTRUMENT ||--o{ ITEM_GRANT : disclosed_by
    INSTRUMENT ||--o{ VALUATION : has
    INSTRUMENT o|--o{ COMMITMENT : schedules
    COMMITMENT ||--o{ OCCURRENCE : generates
    OCCURRENCE ||--o{ SETTLEMENT : reconciles
    OCCURRENCE ||--o{ ALLOCATION : receives
    FAMILY ||--o{ CONTRIBUTION : plans
    INSTRUMENT ||--o{ DOCUMENT : attaches
```

| Milestone | Entities and key fields | Integrity and access rules |
| --- | --- | --- |
| M0 | `users`: ID, normalized username, credential hash, status. `sessions`: token hash, user ID, expiry, revocation. `user_activity_events`: actor ID, event code, outcome, time, request ID. | Unique normalized username and session hash, session FK to user, bounded sanitized activity. Use synthetic data and verify that one user cannot access another user's record. |
| M1 | `families`, `memberships`, `invitations`: group, member, role, intended recipient, expiry and state. | Unique membership per user and family. Verify recipient and update invite and membership in one transaction. Family role is separate from record disclosure. |
| M1 | `instruments`, `valuations`, `joint_interests`, `item_grants`: owner, type, status, revision, dated amount, grant scope and revocation. | Exactly one personal or family owner per instrument. Represent a joint item once. A grant can disclose an instrument without designating it as available spending money. |
| M1 | `commitments`, `occurrences`, `settlements`, `allocations`, `contributions`, `goals`, `reminders`. | Preserve scheduled and actual movements separately. Stable occurrence keys and scoped idempotency keys prevent duplicates. Reserve allocated funds without creating cash events. Keep commitments that have no associated instrument. |
| M1 | `calculation_rules`, `audit_events`, `export_requests`: version, effective range, source, result references, actor and action. | Reject overlapping active rules for the same scope or flag missing coverage. Retain rule and input versions for replay. Recheck export permissions when serving the download. |
| M2 | `documents`, `document_passages` and optional model/quote metadata. | Each saved document links to one instrument. Store files in private storage and keep access checks across file metadata, extracted text and retrieval results. |

### Financial representation

- Use stable opaque IDs and foreign keys. Keep ownership, dates, status and money in typed columns. Use a validated detail schema for instrument-specific inputs such as loan reset cadence or an exchange listing. Avoid hiding data used in access checks and balances inside unstructured details.
- Store INR in integer paise, retain currency per amount, and use Decimal for rates, quantities and intermediate amounts. Record both the business-effective date and the UTC time the fact was entered. Preserve unknown amounts as null. Retain superseded valuations and policy revisions where needed to explain historical results.
- Reconcile actual receipts and payments to planned occurrences. Preserve the balance snapshot date and avoid replaying settlements that it already includes. Use a revision check for concurrent edits and an idempotency key plus input comparison for retryable writes.
- Index foreign keys and common owner, family, date and instrument lookups. Enable SQLite foreign keys on every connection. Verify group ownership and current item grants before loading inputs for aggregates, exports or retrieval. Hosted row-level security is a second layer after policy and connection-context tests.

## Alembic migration versioning

| Concern | Convention |
| --- | --- |
| Source control | Store migration scripts in `backend/alembic/versions/` with unique revision IDs and explicit parent revisions. Review generated scripts before committing. Include the model change, tests and Evidence Pack entry together. |
| Published history | After a migration is used in a shared environment, preserve it. Apply a new revision for corrections. Resolve parallel milestone heads through a reviewed Alembic merge before release. |
| Schema and data | Keep sample data in an explicit local seeding procedure. Use reviewed, repeatable backfills for existing data. For disruptive changes, add compatible structures, backfill and verify, switch callers, then remove obsolete fields in a later revision. |
| Independent rule history | An Alembic revision changes the schema or performs a data migration. A rate or policy change normally adds an effective-dated rule version. Preserve the source, effective window and calculation version used for published results. |
| Release | Run migrations explicitly before starting a new release and verify the resulting revision. Take an appropriate backup and rehearse the recovery plan for destructive changes. Use a forward repair or a tested restore when a safe downgrade cannot preserve data. |

## Verification and PostgreSQL cutover

1. **M0 gate:** Migrate an empty SQLite database to the current head. Once a prior revision exists, migrate an older synthetic fixture and verify identity, ownership and constraints. Restore a synthetic backup and recheck isolation and representative values.
2. **Every schema change:** Verify one approved head, constraints and portable query behavior. Include failures for duplicate invite acceptance, stale updates and unauthorized access when those entities exist. Test SQLite table rebuilds and preserve IDs during migration.
3. **Hosted rehearsal:** Bring an empty PostgreSQL database to the same approved Alembic head and run the application checks on it. Copy synthetic SQLite data with a controlled import in dependency order. Compare counts, IDs, dates, balances, settlements and access decisions. Test backups, restoration and rollback before moving real data. Create fresh hosted sessions rather than porting browser session tokens.

Open decisions include migration and backup ownership, approved retention and restore targets, minimum PostgreSQL version, instrument detail schemas and the hosted policy mechanism. The frozen BRD remains the acceptance baseline.
