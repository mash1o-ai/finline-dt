# Net worth and monthly cash flow

**BR-02 · First release · Draft for approval**

[Feature index](README.md) · [Business requirements](../BRD.md#business-requirements)

## Business outcome

Help users reconcile their financial position and monthly surplus with the records behind each figure.

## Requirements

- Show dated net worth as assets less liabilities and provide drill-down to included records and balance dates.
- Show monthly income, outflows, surplus and passive income. Count passive income within total income once. Show EMI, recurring living costs, subscriptions and investment contributions as applicable.
- Use personal records in the individual view and eligible shared records in family totals. Apply shared-record deduplication and label family figures with their coverage.
- Show when inputs are estimated, stale or missing. Distinguish account balances from cash flow, and treat transfers and returned principal separately from earnings.

## Acceptance criteria

- Given ₹38,50,000 in assets and ₹13,65,000 in liabilities, net worth is ₹24,85,000.
- Given ₹95,000 total income including ₹15,000 passive income, and ₹62,400 outflows, show a ₹32,600 surplus. The passive income breakdown does not increase total income.

## Feature relationships

**Depends on** [BR-01 Financial inventory](01-financial-inventory.md), [BR-10 Item privacy and sharing](10-item-privacy.md), [BR-11 Joint records and change history](11-joint-records.md).

**Supports** [BR-07 Financial assistant](07-financial-assistant.md).

## Open decisions

Confirm stale-balance thresholds and default month display.
