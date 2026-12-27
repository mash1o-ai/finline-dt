# US-12-03 · Hosted deletion and recovery

**Release status · Blocked for real customer data.** The opt-in PostgreSQL path has a synthetic integration test. Provider controls, policy publication and a deployment rehearsal remain open. Existing unenrolled PostgreSQL installations continue to accept requests for policy review.

| Task | Evidence and status |
|---|---|
| A · Local deletion | Accepted. Retain the SQLite backup, expiry and session tests. |
| B · Hosted retention | Proposed provider limits below. Privacy and operations review pending. |
| C · Transaction and replay | Implemented for PostgreSQL. Tested against separate databases on a disposable cluster. |
| D · Personal copies | Tested active credentials, documents, finance versions and instrument deletion. Confirm deployment-specific logs, replicas, document vectors, external processors and caches before release. |
| E · Recovery | Local PostgreSQL rehearsal passed. Production-equivalent restore, failure injection and provider evidence pending. |

## User policy for review

After reauthentication and explicit confirmation, end all sessions and family access and remove personal records, documents, derived indexes, model credentials and reset versions from the active database. Transfer family administration first. Shared history and settled contributions remain under a former-member identifier. Open pledges are withdrawn. Pseudonymous family audit rows become eligible for removal at 90 days and are swept at startup and hourly. Downloaded copies held by recipients cannot be recalled.

Require provider-enforced expiry of backups and point-in-time recovery data within 30 days across all copies. The application checks the submitted restore timestamp. It cannot expire provider backups itself. The separate recovery ledger retains a hashed account identifier, former ID, deletion time and successor IDs. Its retention, minimisation, access and secure disposal need explicit policy approval. No provider-side deletion guarantee is implied.

## Controlled deployment

1. Keep the deployment private. Run migrations first. Provision a dedicated PostgreSQL ledger **outside the application restore domain** with independent durability, encrypted connections and restricted credentials. Store its psycopg connection string in the backend secret FINLIFE_DELETION_DSN. Use a direct connection and set a connection timeout. Never commit it.
2. With writers stopped and no previous enrolment, run `python -m app.hosted_retention enrol` inside the backend environment. This creates the application binding and independent ledger tables. Use separate provisioning and runtime privileges. Restrict runtime ledger permissions to reading, appending erasure records and advancing the checkpoint. Take a fresh managed snapshot and exclude earlier snapshots from promotion. Never enrol a restore or replace a missing ledger with an empty one.
3. Start with the same ledger configured. A confirmed purge runs under the application write lock. The ledger commits before the active database acknowledges deletion. If interrupted between commits, checkpoint mismatch blocks new requests. Stop all workers and reconcile offline. Require a single writable application deployment per ledger.
4. Restore only to isolated staging. Stop writers. Verify the provider snapshot timestamp and ledger against independent operational records. Run `python -m app.hosted_retention reconcile --snapshot-at EPOCH_SECONDS` with the original ledger and restored database. Repeating replay is safe. It invalidates sessions, exports and pending deletion requests. An absent successor account blocks recovery. A successor account present before joining can regain membership only from the recorded transfer. Never invent a replacement administrator.
5. Refuse traffic on any mismatch, missing ledger, missing sequence or expired backup. Verify deletion, surviving membership, permissions and clean sign-in before promotion. A coordinated rollback of both databases cannot be detected by comparing their checkpoints alone. Keep independent evidence of the latest sequence.

## Repeatable rehearsal

Run `python -m pytest tests/test_hosted_retention.py` from backend with FINLIFE_TEST_CLUSTER set to a disposable PostgreSQL URL with CREATEDB permission. The test creates and drops three isolated databases. It verifies admin transfer, authenticated deletion, stale sessions, private data removal, shared bill history, replay twice, missing configuration, incomplete ledger and expired restore point. Also run the local retention browser and acceptance suites. Before release repeat on the chosen infrastructure with a real provider restore, interrupted commits and proof of physical expiry.
