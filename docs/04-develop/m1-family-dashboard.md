# M1 Family Dashboard and account controls

Choose **Dashboard** and then **Dashboard scope** to switch between Individual and an accepted family. Each family report reads membership, grants and canonical group records in one database snapshot. Pending invitations provide no dashboard access. Changing scope clears the previous report, and browser focus or **Refresh family dashboard** reloads it.

## What appears in family reports

- **Current position** includes authorized shared balances and canonical joint records. A personal instrument linked to a joint item contributes through the canonical record once. Visibility-only balances are used for net worth. They provide no bill coverage.
- **Recorded history** includes dated joint balance observations and any personal balance history explicitly enabled by its owner. In **My money → Sharing preview**, select **Also share dated balance history** to include this data. Sharing established before migration `0008` remains current-balance only. Missing periods stay blank, and recorded receipts and payments have a separate chart.
- **Projected gaps and reminders** use group bills, due dates, received amounts, recorded payments and eligible pledges. Choose a 30- or 90-day view. The first projected gap is the first date with an uncovered amount. Private account activity cannot affect a family projection. A group goal shows its target, recorded receipts, eligible pledges and remaining gap.
- A revoked or archived personal grant no longer contributes to newly requested reports, charts or exports. Separately created joint records remain group records. Previously downloaded copies are outside the application's control.

## Local exports

Under **Account and data**, choose Individual or an accepted family and confirm your passphrase. The request lasts 15 minutes and stores the scope and requester only. Download returns JSON regenerated from the then-current permissions. Leaving a family blocks access to outstanding export requests for that family. A revoked item is excluded when another authorized member downloads an outstanding family request. Authentication data and another person's private records are outside the export.

## Pending retention decision

Account deletion requests require the current passphrase and can be withdrawn. They remain pending review because the frozen plan requires an approved retention and joint-record policy before executing deletion or ending access. The tracker keeps US-12-03 blocked.

The policy still needs decisions on how quickly access ends, when owned personal records are purged, whether and for how long the application keeps pseudonymized joint audit history, when backups age out, and how restore procedures honor deletions. Existing family departure behavior clears payer and edit authority, withdraws open pledges, and preserves jointly maintained records and received contributions. An account deletion policy must explicitly address how that behavior applies to the account's final family membership, including a sole administrator.

### Proposed local deletion policy for approval

For the synthetic-data POC, end all sessions and family access when an approved deletion executes. Remove the account's personal records from the active database in the same operation. Retain group-owned records, received contributions and required audit events under a pseudonymous former-member identifier, with the existing departure rules for private links, open pledges and payer assignments. Require the sole administrator to transfer administration before deletion can execute. Approval still needs to specify the retention period for pseudonymous audit data and how separately saved local backups are handled. Hosted retention and restore require their own approved policy.

## Verification

Migration `0008` adds the history-consent field and request storage. Existing grants opt out of history. The [API acceptance suite](../../tests/test_family_dashboard_acceptance.py) covers membership, scoped totals, revoked access, exports, pending deletion requests, and the two-account workflow with IP connections blocked. The [browser flow](../../frontend/tests/inventory.spec.ts) checks scope switching and revocation with external requests blocked.
