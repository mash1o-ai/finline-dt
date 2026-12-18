# M1 Family Dashboard and account controls

Choose **Dashboard** and then **Dashboard scope** to switch between Individual and an accepted family. Each family report reads membership, grants and canonical group records in one database snapshot. Pending invitations provide no dashboard access. Changing scope clears the previous report, and browser focus or **Refresh family dashboard** reloads it.

## What appears in family reports

- **Current position** includes authorized shared balances and canonical joint records. A personal instrument linked to a joint item contributes through the canonical record once. Visibility-only balances are used for net worth. They provide no bill coverage.
- **Recorded history** includes dated joint balance observations and any personal balance history explicitly enabled by its owner. In **My money → Sharing preview**, select **Also share dated balance history** to include this data. Sharing established before migration `0008` remains current-balance only. Missing periods stay blank, and recorded receipts and payments have a separate chart.
- **Projected gaps and reminders** use group bills, due dates, received amounts, recorded payments and eligible pledges. Choose a 30- or 90-day view. The first projected gap is the first date with an uncovered amount. Private account activity cannot affect a family projection. A group goal shows its target, recorded receipts, eligible pledges and remaining gap.
- A revoked or archived personal grant no longer contributes to newly requested reports, charts or exports. Separately created joint records remain group records. Previously downloaded copies are outside the application's control.

## Local exports

Under **Account and data**, choose Individual or an accepted family and confirm your passphrase. The request lasts 15 minutes and stores the scope and requester only. Download returns JSON regenerated from the then-current permissions. Leaving a family blocks access to outstanding export requests for that family. A revoked item is excluded when another authorized member downloads an outstanding family request. Authentication data and another person's private records are outside the export.

## Approved local POC deletion policy

1. Under **Account and data**, request deletion with your passphrase. Confirm the permanent action and re-enter your passphrase to execute it. The application ends all sessions and family access and removes personal records from the active SQLite database in one transaction.
2. Group records, contributions and financial observations survive. The application assigns a new former-member ID with no sign-in credentials. It clears payer and edit authority, removes links to personal records, and withdraws open pledges. A sole administrator must transfer administration before deletion can execute.
3. Audit events pseudonymized by deletion expire after **90 days from deletion**. Financial group history is stored separately from audit events, so expiring audit entries does not remove group balances or payments.
4. Managed local backups expire **30 days from creation**. The restore command checks age and integrity and reapplies deletions before replacing the active database. It also clears restored sessions and export requests. Stop the local server before restoring. If a restored snapshot predates an admin transfer and the recorded successor was not already a member, the restore leaves the group without an administrator.
5. Local deletion passed [M1 acceptance](../06-deliver/m1-signoff.md). Hosted deletion is disabled. **US-12-03 remains blocked** pending the [hosted account deletion release gate](../06-deliver/m1-signoff.md#hosted-account-deletion-release-gate).

### Managed backups and restore

Run these commands from `backend/`, using the same `FINLIFE_DB` for all operations.

```sh
uv run --offline --no-sync python -m app backup
uv run --offline --no-sync python -m app restore /path/printed/by/backup
uv run --offline --no-sync python -m app prune
```

Managed snapshots and the independent deletion ledger live in the `<database>.retention` directory beside the active database. Preserve that directory and its deletion ledger outside the snapshot being restored. A missing ledger blocks managed restore. Deletion writes the live purge and restore entry together under SQLite rollback journaling. If you keep an independent copy of the directory, preserve the **current** deletion ledger to avoid replaying an older ledger. The app cannot expire manually copied files or revoke downloaded exports. Automated pruning runs at local startup and hourly while the app runs. When the app is stopped, the `prune` command applies the same cutoffs.

## Verification

Migration `0008` adds the history-consent field and request storage. Existing grants opt out of history. Migration `0009` adds pseudonymous account markers, audit expiry and durable group financial history. The [local retention test](../../tests/test_local_retention_acceptance.py) verifies immediate deletion, managed restore, 30-day backup expiry and 90-day audit expiry. The [API acceptance suite](../../tests/test_family_dashboard_acceptance.py) covers membership, scoped totals, revoked access, exports, local deletion requests, and the two-account workflow with IP connections blocked. The [browser flow](../../frontend/tests/inventory.spec.ts) checks scope switching and revocation with external requests blocked.
