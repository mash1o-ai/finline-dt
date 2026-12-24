# In-app support tickets

**BR-16 · Milestone 2 enhancement · Approved for planning on 13 December 2026**

**Local pilot · 24 December 2026.** [Help and Support](../../04-develop/m2-api.md#slice-7--help-and-support) uses a deployment-managed operator ID list, self-assignment and release, requester-visible status history, private operator notes and explicit diagnostic consent. Reopening requires operator review. The open decisions below apply to rollout.

## User workflow

- Provide a **Help and Support** page where signed-in users can submit a ticket with a category, subject and description. Categories include account access, family sharing, financial calculations, documents and other issues. Let users optionally attach a previewable, sanitized diagnostic summary or request ID. Require explicit confirmation of what will be sent.
- On submission, return a ticket reference and show it under **My Tickets**. Retried submissions produce one ticket. Show the status, latest update, message history and next action. Users can reply and receive an in-app notification when support responds or changes the status.
- Track statuses **Open**, **In progress**, **Waiting for user**, **Resolved** and **Closed**. Let a user request reopening of a resolved ticket under the approved policy. Provide separately documented recovery guidance if the user cannot sign in to submit a ticket.

## Support workflow and privacy

- Give authorized support operators a dedicated queue with category, priority, status and assignee. They can triage, assign, request information, reply in the ticket, and record a resolution. Escalate suspected disclosure or corruption through the incident process.
- Enforce access on ticket lists, detail, messages and notifications. The requester and operators authorized for that ticket can access it. Family membership and family-admin privileges grant no access to another member's tickets. Keep internal notes restricted to operators and audit assignment and status changes.
- Support ticket access grants no standing access to the financial inventory or private documents. Avoid copying credentials, balances, financial records, raw logs or document contents into diagnostics. Any exceptional access to user data follows the separate audited procedure in the [security design](../../03-design/security-design.md#authorization-and-tenant-isolation).
- Keep submission, operator responses and follow-up inside FinLife. The feature requires no external helpdesk or email integration. An offline demonstration can use separate synthetic requester and operator accounts in the same local instance.

## Acceptance criteria

- Submit an issue, retry it, and verify one ticket and one reference. An authorized operator assigns it, replies, and resolves it. The requester sees the in-app notification, conversation and final status, and can request reopening.
- A different user, including a family admin, cannot see the ticket or its messages through lists or a direct link. A requester cannot see operator-only notes or queue controls.
- A requester previews and elects to include a diagnostic reference. The stored context contains only the allowlisted diagnostic fields. The operator can correlate the request without gaining access to the user’s financial records.

## Open planning decisions

Confirm queue ownership, response targets, retention and reopening rules, and the recovery channel for users who cannot sign in. Keep support attachments out of the first ticket workflow until file handling and retention are approved.
