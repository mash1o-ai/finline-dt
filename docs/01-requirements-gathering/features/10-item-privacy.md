# Item privacy and sharing

**BR-10 · First release · Frozen planning baseline v0.6**

[Feature index](README.md) · [Business requirements](../BRD.md#business-requirements)

## Business outcome

Give owners individual control over which financial items contribute to family views.

## Requirements

- Show a preview of what the family can see before sharing. Keep linked private items, identifying labels and their values out of family details and calculations. Explain before sharing that previously downloaded copies are outside FinLife’s ability to recall.
- Keep each personal item private by default. Owners can change its visibility independently when creating or editing it, regardless of category.
- Allow sharing and revocation per item. Joining a group or becoming an admin does not grant access to a member’s private items.
- Enforce permission before displaying or calculating family records, totals, forecasts, reminders, exports and later assistant answers. Do not reveal private item details through derived results.
- Recompute affected family outputs after revocation and retain the owner’s individual record and projections. Apply access rules after membership changes.

## Acceptance criteria

- Sharing a property linked to a private mortgage shows the property in family assets and excludes the mortgage from family disclosures and calculations. After revocation, new family views, reminders, drill-downs and exports exclude the item.
- A member shares a ₹50,000 account and keeps a ₹20,000 deposit private. Both appear in their individual dashboard. Only the ₹50,000 account contributes to family results.
- After revocation, the ₹50,000 account is removed from family results and remains visible to its owner. A different member, including an admin, cannot retrieve it via a new export or reminder.

## Feature relationships

**Depends on** [BR-12 Account and data controls](12-account-data-controls.md).

**Supports** [BR-01 Financial inventory](01-financial-inventory.md), [BR-02 Net worth and monthly cash flow](02-dashboard.md), [BR-03 Income to commitment mapping](03-income-allocation.md), [BR-04 Calendar and reminders](04-calendar-reminders.md), [BR-05 Verified document imports](05-verified-imports.md), [BR-06 Scenario simulator](06-scenario-simulator.md), [BR-07 Financial assistant](07-financial-assistant.md), [BR-08 Baseline financial digital twin](08-baseline-digital-twin.md), [BR-09 Family group and shared planning](09-family-planning.md), [BR-11 Joint records and change history](11-joint-records.md).

## Open decisions

Confirm the family net worth rule of shared items only and define the behavior of linked records where a related item stays private.
