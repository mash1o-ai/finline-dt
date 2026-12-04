# Joint records and change history

**BR-11 · First release · Draft for approval**

[Feature index](README.md) · [Business requirements](../BRD.md#business-requirements)

## Business outcome

Represent jointly owned items once and let authorized members see how shared financial records changed.

## Requirements

- Recognize multiple authorized links to the same joint asset, account or debt as a single record within the group.
- Count the record once in family totals and its shared payment once in the family forecast. Make any personal ownership amounts explicit where applicable.
- Restrict edits to permitted participants. For shared edits, record who changed the item and when, and respect record access when displaying history.
- Define how ownership, editing rights and shared obligation continuity are handled when a member leaves or deletes their account.

## Acceptance criteria

- Two people link the same ₹10,00,000 asset and ₹3,00,000 debt. The assets and liabilities contribute ₹10,00,000 and ₹3,00,000 respectively once each.
- An authorized valuation change appears in shared history with editor and timestamp. An unauthorized edit leaves the financial values unchanged.

## Feature relationships

**Depends on** [BR-01 Financial inventory](01-financial-inventory.md), [BR-10 Item privacy and sharing](10-item-privacy.md), [BR-12 Account and data controls](12-account-data-controls.md).

**Supports** [BR-02 Net worth and monthly cash flow](02-dashboard.md), [BR-09 Family group and shared planning](09-family-planning.md).

## Open decisions

Confirm who may edit joint records, ownership handling on departure, and personal allocation of jointly held balances.
