# Account and data controls

**BR-12 · First release · Draft for approval**

[Feature index](README.md) · [Business requirements](../BRD.md#business-requirements)

## Business outcome

Protect personal financial data and give an identifiable account holder control over their information.

## Requirements

- Define invite expiry and recovery, access termination timing, retention and account deletion effects on jointly managed items. Recheck eligibility before delivering a requested export.
- Require individual sign-in and keep personal records associated with the authenticated owner. Enforce permissions for group access.
- Support export of owned records and group records the member is eligible to access. Apply the same permission check to the produced export.
- Support account deletion under a published retention policy that defines account access termination, deletion timing, audit retention and continuity of authorized joint records.
- Encrypt stored financial data and documents in transit and at rest. Collect the information required for enabled workflows and omit sensitive financial values from routine logs.

## Acceptance criteria

- If a member requests an export and access ends before download, block the download or regenerate it with currently eligible data. An expired invite grants no access.
- An account export contains the caller’s private data and authorized shared details and excludes the private details of another member.
- After account deletion takes effect, sign-in and group access for that account are disabled. Data handling follows the published retention and joint record policies.

## Feature relationships

Provides the sign-in and data controls used by the other features.

**Supports** [BR-01 Financial inventory](01-financial-inventory.md), [BR-05 Verified document imports](05-verified-imports.md), [BR-09 Family group and shared planning](09-family-planning.md), [BR-10 Item privacy and sharing](10-item-privacy.md), [BR-11 Joint records and change history](11-joint-records.md).

## Open decisions

Confirm authentication and recovery rules, export format, data retention periods, and account-deletion effects on jointly managed records.
