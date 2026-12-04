# Financial inventory

**BR-01 · First release · Draft for approval**

[Feature index](README.md) · [Business requirements](../BRD.md#business-requirements)

## Business outcome

Maintain a complete record of what a person earns, owns, owes and pays across providers.

## Requirements

- Require fields by use. Net worth needs ownership and dated valuation. Forecasting needs direction, amount and date or recurrence. Allow incomplete records and mark affected results. Record a SIP holding and its contribution schedule as linked records, with only the holding counted as an asset.
- Support manually entered bank and salary accounts, current and savings accounts, wallets and cash. Capture owner, institution where applicable, balance and balance date.
- Support salary, rent, freelance and business earnings, pensions, dividends and deposit interest. Capture amount, availability date, recurrence and passive income classification.
- Support stocks, mutual funds and SIPs, FDs, RDs, PPF, EPF, NPS, gold, crypto and chit funds. Capture dated value, contributions, payout and maturity where applicable.
- Support credit cards and home, car, personal, gold and insurance policy loans. Capture outstanding amount, due date, EMI or minimum payment, expected closure and relevant fees.
- Support property, vehicles, life and term insurance, health and vehicle policies, subscriptions, utilities, and household expenses. Capture valuation, renewal, premium and payer where applicable. Support personal goals with target amount, target date and planned contributions.
- Allow custom entries and links between related records such as a home and its mortgage. Record ownership, source, status and applicable dates. Preserve unknown values and surface stale valuations.

## Acceptance criteria

- An existing mutual fund holding of ₹40,000 with a ₹5,000 upcoming SIP contributes ₹40,000 to current net worth and one ₹5,000 future outflow.
- Given a property and its ₹13,65,000 mortgage, both appear in the register and feed their respective asset and liability totals.
- Given a custom subscription with a monthly charge and a known renewal date, its next charge appears in the calendar. Given an asset with unknown value, its value is shown as missing and the affected total is marked incomplete.

## Feature relationships

**Depends on** [BR-12 Account and data controls](12-account-data-controls.md), [BR-10 Item privacy and sharing](10-item-privacy.md).

**Supports** [BR-02 Net worth and monthly cash flow](02-dashboard.md), [BR-03 Income to commitment mapping](03-income-allocation.md), [BR-04 Calendar and reminders](04-calendar-reminders.md), [BR-05 Verified document imports](05-verified-imports.md), [BR-08 Baseline financial digital twin](08-baseline-digital-twin.md), [BR-11 Joint records and change history](11-joint-records.md).

## Open decisions

Confirm minimum fields and which products require generated schedules. The current loan assumption is user-entered amounts, balances and dates.
