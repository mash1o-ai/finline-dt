# FinLife security design

**Status:** Proposed for review. Applies to the [Foundation LLD](foundation-lld.md), with an additional security gate for public hosting.

## Deployment and trust boundaries

| Mode | Access | Data and services |
| --- | --- | --- |
| Offline POC | Loopback only, with local usernames and passwords. Use a local procedure to bootstrap test accounts. | Local SQLite and synthetic data. No outbound dependency after setup. Do not expose this deployment to the internet. |
| Public hosted application | Accessible HTTPS site with self-service sign-up. Each adult has an individual account and can use the Individual Dashboard before joining a family. | Private PostgreSQL, private document storage when added, managed keys and encrypted backups. Public hosting needs its own capacity, cost and security approval. |

Treat clients, uploaded documents, provider responses and AI output as untrusted. FastAPI resolves identity, ownership and the permitted data scope on every protected operation. Give database, worker and storage identities only the permissions needed for their jobs. Keep development and production credentials and data separate.

## Authentication and recovery

- **Easy onboarding:** Propose passkeys as the public sign-in option, with a verified email address for account notices and a recovery workflow. Offer an accessible fallback for people whose devices cannot use passkeys. If passwords are enabled, allow password managers and long passphrases, reject known compromised passwords, rate-limit attempts and hash passwords with Argon2id through a maintained library.
- **Session protection:** Use opaque, expiring server-side sessions with Secure, HttpOnly and appropriate SameSite cookies under HTTPS. Protect state-changing requests against request forgery, rotate sessions on authentication or privilege changes, and support revoking one session or signing out everywhere. Require recent authentication for exports, account deletion, sign-in method changes and account recovery changes. Require phishing-resistant MFA for operator accounts.
- **Safe recovery:** Offer backup recovery codes and enrollment of a second passkey. Use short-lived, single-use recovery tokens, notify the account owner and revoke existing sessions after successful recovery. Use neutral responses to avoid disclosing whether an account exists. Review recovery when all enrolled factors are lost. Family admins have no account recovery privileges.
- **Accessible UI:** Support keyboard navigation, visible labels and useful failure messages. Invitations bind to the intended account, expire and require sign-in before acceptance. A pending or forwarded invite grants no access.

## Authorization and tenant isolation

1. **Identify the request scope.** Determine the authenticated user and current individual or family membership server-side. Any client-supplied record or group ID is only a reference.
2. **Check the action and record.** Deny by default. Separate family administration, item ownership, edit rights and payer responsibility. Grant access per item. A contribution can be shared without exposing salary or account data. Joint records count once. PostgreSQL tenant-scoped queries and row-level policies can provide a second layer in hosted mode after their coverage is verified.
3. **Filter before calculating.** Apply permissions before producing charts, totals, forecasts, audit history and exports. Exclude revoked data from subsequent responses and invalidate scoped summaries and pending downloads. Previously downloaded copies remain outside FinLife's control.
4. **Extend the same checks to documents and AI.** Sharing an instrument leaves its documents private. Enforce access on files, extracted passages, embeddings, citations and cached answers. Index permissions are checked again before retrieval and model submission. External AI processing requires explicit provider and data-scope consent. Model output cannot write financial records or grant access.
5. **Limit support and operator access.** Give operators separate accounts and audit elevated actions. Require a scoped, time-limited reason for exceptional access. User diagnostics expose sanitized personal activity and request references.

## Data storage and lifecycle

| Area | Proposed controls |
| --- | --- |
| Database and files | Encrypt hosted storage, documents and backups at rest and use TLS in transit. Use private network access and storage policies. Authorize each file retrieval. If short-lived links are used, document their expiry and revocation limits. Validate file types and sizes, quarantine uploads until accepted, and isolate parsing. |
| Keys and credentials | Keep secrets outside code and the browser. Use a managed key or secret store for hosted deployments, with restricted access, rotation and an audit trail. Document local file permissions and device encryption before allowing real data in a local deployment. |
| Data minimization | Collect only needed identifiers and financial fields. Keep tokens, passwords, documents, balances and raw request bodies out of logs, telemetry and diagnostics. Mark sensitive API responses as private and prevent persistent browser caching. |
| Retention and deletion | Publish retention periods for records, documents, derived text, exports, logs and backups. Revoke access promptly, remove data according to policy and prevent restored backups from republishing deleted records. Define what happens to jointly managed data when a member leaves or deletes their account. |
| Backup and recovery | Use encrypted, access-controlled backups. Rehearse a restore and verify balances, memberships, grants and deletions afterward. Agree recovery time and acceptable data loss before a public launch. |

## Public launch checks

- Verify accessible sign-up, passkey fallback, expired invites, recovery, session revocation and rate limits. Verify step-up authentication for sensitive actions.
- Run access-isolation tests as unrelated users, owners and family admins against direct API reads, search, charts, exports and later RAG. Exercise revoked membership during export creation and download.
- Verify that hosted databases and file storage are private, secrets are separated by environment, and test secrets and financial values do not appear in logs or support summaries. Run dependency and secret scans and review web security headers.
- Complete a backup restore exercise and security review before accepting real financial data. Assign owners for alerts, security patches, incident response, abuse reports, and privacy requests. Confirm applicable obligations in launch jurisdictions.

**Design decisions still open:** Hosted identity and email providers or self-hosted equivalents, recovery fallback, encryption and key ownership, retention periods, backup targets, and the scope and cost of a public launch.
