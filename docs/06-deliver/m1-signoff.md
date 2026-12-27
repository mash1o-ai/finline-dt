# M1 local acceptance

**M1 complete · 22 December 2026.** The product owner accepted the [refreshed UI](m1-ui-approval.md) and local scope at [1833a63](https://github.com/mash1o-ai/finline-dt/commit/1833a63). [Feature validation](https://github.com/mash1o-ai/finline-dt/actions/runs/51125259759) and [foundation and M1](https://github.com/mash1o-ai/finline-dt/actions/runs/51125259739) passed. Carry the hosted US-12-03 gate forward separately.

## Original acceptance

**Accepted on 18 December 2026 for the offline POC with synthetic data.** The project owner approved accepting the local scope of US-12-03 and carrying hosted deletion forward as a release gate. The accepted application revision is [`d835a17`](https://github.com/mash1o-ai/finline-dt/commit/d835a176c407660532dcd6de9d53d128f71276cb) on `phase-1-personal-family-planning`, with [Alembic revision 0009](../../backend/alembic/versions/0009_local_retention.py).

## Acceptance evidence

| Scope | Verified outcome |
| --- | --- |
| Individual planning | The [forecast walkthrough](../../frontend/tests/forecast.spec.ts) verifies a projected cash gap and horizon switching. The [calendar walkthrough](../../frontend/tests/calendar.spec.ts) verifies reminders, allocation, partial payment and closure. |
| Family planning and privacy | The [two-account browser walkthrough](../../frontend/tests/inventory.spec.ts) verifies that sharing is opt-in and revocable. The [family dashboard acceptance suite](../../tests/test_family_dashboard_acceptance.py) verifies permission-filtered reports, history opt-in, revocation and export isolation. |
| US-12-03 local deletion | The [browser check](../../frontend/tests/retention.spec.ts) verifies explicit confirmation and failed sign-in after deletion. The [API and restore test](../../tests/test_local_retention_acceptance.py) verifies the admin-transfer guard, immediate revocation, active-data purge, continuity of shared payments and contributions, deletion replay, and 30-day backup and 90-day pseudonymous audit expiry. |
| M0 regression | The accepted commit passed [Feature validation](https://github.com/mash1o-ai/finline-dt/actions/runs/50118137241) and [M0 foundation](https://github.com/mash1o-ai/finline-dt/actions/runs/50118137436), including the two-image Compose smoke test. |

The acceptance rerun passed all 42 registered checks, 27 backend tests, nine Chromium tests, the React component test, TypeScript checking, and the frontend build. The [completion tracker](../02-plan/completion-tracker.csv) records 41 complete stories and one blocked story, US-12-03. Its local acceptance case passed. The story stays blocked for hosted execution. See the [M1 validation report](../05-test/m1-validation.md) and [Evidence Pack](../CODEX-EVIDENCE-PACK.md) for test and delivery history.

## Hosted account deletion release gate

See the [PostgreSQL implementation and recovery checklist](hosted-deletion.md) for US-12-03 A–E.

Before a hosted release accepts real customer data, approve the published retention and restore policy, implement it on the chosen infrastructure, and pass a synthetic staging rehearsal. The read-only dummy-data walkthrough can operate independently.

- **Active records and access.** Use the proposed managed PostgreSQL design to revoke all sessions and family access and purge personal records in a single database transaction after reauthentication and confirmation. Require sole admins to transfer control first. Preserve settled group history under a former-member ID, withdraw open pledges, and revoke access to pending exports. Check which stored files, exports, and derived copies exist at launch and verify their deletion or expiration.
- **Retention.** Carry forward 30 days for backups and 90 days for pseudonymous audit events as proposed hosted limits. Confirm that the selected provider can meet them across snapshots, restore points, and replicated copies, and review applicable obligations before publishing the limits.
- **Recovery.** Keep a durable deletion record independent of app database restore points. Make it recoverable before reporting deletion complete, and make replay safe to repeat after an interruption. Keep the restored system private until reconciliation verifies all deletions and invalidates stale sessions and exports. A missing or incomplete deletion record blocks promotion.
- **Acceptance.** Restore a snapshot taken before deletion and admin transfer, including a case where the successor had yet to join. Verify that the deleted account remains inaccessible, private data stays erased, and surviving family history has a valid administrator. Rehearse the missing-ledger case and verify that the restored instance cannot serve traffic.

The [local restore procedure](../04-develop/m1-family-dashboard.md#approved-local-poc-deletion-policy) can leave a restored group without an administrator if the successor was absent from the snapshot. This limitation is recorded in local acceptance. The hosted rehearsal must cover it before release.
