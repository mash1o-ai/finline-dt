# Design

The proposed [M2 architecture](HLD.md#m2-architecture), [module design](foundation-lld.md#m2-module-design) and [OpenAPI draft](m2-openapi.yaml) extend the frozen baseline for review. See the [implementation plan](../04-develop/m2-implementation-plan.md).

Use the [existing FinLife UI design pack](FinLife-UI-concepts.pdf) as the screen reference for demos and design reviews.

**Status:** Design baseline frozen on 2026-12-15 by user approval.

- Keep `frontend/` and `backend/` separate from M0. The frontend owns screens and presentation. The backend owns business rules, calculations, authorization and persistence.
- Keep database schema changes in `backend/alembic/` and version them in Git. Verify SQLite migrations and restore in M0.
- Use the existing UI design pack and the [test design](../05-test/TDD.md) alongside the HLD and LLD. Deliver in M0 → M1 → M2 order.

The freeze establishes the design reference for delivery. Open decisions in the detailed documents retain their recorded status. Implementation requires separate approval.

The [high-level design](HLD.md) and [architecture diagrams](architecture-diagram.md) describe the frozen architecture baseline.

The [UI design proposal](ui-design-pack.md) and [six screen concepts](FinLife-UI-concepts.pdf) illustrate mobile onboarding, personal and family dashboards, history, reporting and forecasting for design review.

The [Foundation low-level design](foundation-lld.md) covers frontend routes, backend contracts, persistence and verification for M0 and M1, plus proposed M2 extension contracts.

The [security design](security-design.md) covers local and public access, authorization, storage and launch checks.

The [database design](database-design.md) covers the logical schema, Alembic versioning, backup validation and the PostgreSQL cutover.

Store user flows, interface designs, data models, financial calculation rules, sharing and access rules, architecture decisions, and acceptance cases here. Trace each design to the requirements it serves.

Review the personal forecast and family sharing workflows, including incomplete inputs and revoked access. Record design approval and obtain explicit user approval before starting implementation.
