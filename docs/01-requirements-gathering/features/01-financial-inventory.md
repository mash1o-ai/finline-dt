# Financial inventory

**BR-01 · First release · Frozen planning baseline v0.6**

[Feature index](README.md) · [Business requirements](../BRD.md#business-requirements)

## Business outcome

Maintain a complete record of what a person earns, owns, owes and pays across providers.

## Requirements

- Require fields by use. Net worth needs ownership and dated valuation. Forecasting needs direction, amount and date or recurrence. Allow incomplete records and mark affected results. Record a SIP holding and its contribution schedule as linked records, with only the holding counted as an asset.
- Support manually entered bank and salary accounts, current and savings accounts, wallets and cash. Capture owner, institution where applicable, balance and balance date.
- Support stocks, mutual funds and SIPs, FDs, RDs, PPF, EPF, NPS, gold, crypto and chit funds. Capture dated value, contributions, payout and maturity where applicable.
- Support credit cards and home, car, personal, gold and insurance policy loans. Capture outstanding amount, due date, EMI or minimum payment, expected closure and relevant fees.
- For loans, capture fixed, floating or hybrid rate terms and preserve dated rate history. Record the current annual rate, benchmark and spread, reset date or cadence, remaining tenure, and applicable caps, floors and repayment treatment where known. Link policy or lender notices and revised schedules to the loan.
- Support property, vehicles, life and term insurance, health and vehicle policies, subscriptions, utilities, and household expenses. Capture valuation, renewal, premium and payer where applicable. Support personal goals with target amount, target date and planned contributions.
- Allow custom entries and links between related records such as a home and its mortgage. Record ownership, source, status and applicable dates. Preserve unknown values and surface stale valuations.

### Income streams and other receipts

| Category | First-release manual coverage |
| --- | --- |
| Fixed and variable earnings | Salary, bonuses, commissions, overtime, freelance invoices, gig work, and business or seasonal earnings. |
| Recurring income and support | Rent, pensions, annuities, benefits, maintenance or child support, and recurring gifts or remittances. |
| One-off receipts | Tax refunds, reimbursements, insurance claims, gifts, and inheritances. Record severance as one-off earnings when applicable. |
| Investment and savings payouts | Dividends, bond coupons, interest, fund distributions, chit fund payouts, and FD or RD maturities. Record known income and returned principal separately. |
| Other cash movements | Asset sale proceeds, loan proceeds, internal transfers, and family contributions. Classify them separately so receipt of cash alone does not inflate earned or passive income. |

- Allow custom sources and recurring, irregular or one-off schedules. Create one occurrence for a one-off receipt. Capture the owner, expected amount and date, and spendable amount net of known deductions. Identify unknown deductions, values or dates.
- Distinguish estimated, confirmed, partially received, received, and overdue receipts. Record each actual amount and receipt date against the expected occurrence. Keep the unpaid portion separate, and update the forecast when its expected date changes.
- Preserve the owner's item-level sharing choice. A declared family contribution can use private income without disclosing the underlying source, gross amount, deductions or receipt details.

### Chit funds

- Record the operator and scheme name, owner, start and end dates, instalment schedule, payout status and any reference the user chooses to supply. Support dated changes to the gross instalment, discounts or credits, fees and net amount due when the applicable terms are known.
- Record expected and received payout dates and amounts separately from contributions. Show known remaining instalments after payout, and close the record only when remaining obligations are settled or explicitly closed.
- Show the position in the Individual Investments view and link scheduled net payments to the calendar and income allocation. Apply per-item sharing. Flag uncertain payout dates or amounts and exclude them from confirmed funding coverage.
- Keep net worth and cash movements separate. Include only a supported, dated position value in net worth. Record payouts as cash receipts and classify any separately evidenced income component. Use verified scheme terms and effective-dated rules before calculating distributions, discounts, fees or any statutory treatment.

## Acceptance criteria

- A chit instalment of ₹8,000 with a confirmed ₹500 credit is ₹7,500 due. Assigning ₹5,000 in eligible FD interest leaves ₹2,500 to fund. An expected payout without a confirmed date cannot satisfy confirmed coverage.
- A ₹75,000 payout received in March creates one cash inflow. Scheduled April and May instalments remain due. With no separately evidenced income component, the payout is not included in passive income.

- A ₹20,000 invoice has ₹8,000 received on 8 December and ₹12,000 still outstanding. Show ₹8,000 received once and ₹12,000 expected or overdue, according to its remaining due date.
- A one-off ₹6,000 tax refund appears once in cash receipts, does not recur the next month, and is classified as a refund.
- An FD maturity that releases ₹1,00,000 principal and ₹5,000 interest adds ₹1,05,000 to available cash and ₹5,000 to passive income. If the split is unknown, flag it and avoid classifying the full amount as income.

- An existing mutual fund holding of ₹40,000 with a ₹5,000 upcoming SIP contributes ₹40,000 to current net worth and one ₹5,000 future outflow.
- Given a property and its ₹13,65,000 mortgage, both appear in the register and feed their respective asset and liability totals.
- Given a custom subscription with a monthly charge and a known renewal date, its next charge appears in the calendar. Given an asset with unknown value, its value is shown as missing and the affected total is marked incomplete.

## Feature relationships

**Depends on** [BR-12 Account and data controls](12-account-data-controls.md), [BR-10 Item privacy and sharing](10-item-privacy.md).

**Supports** [BR-02 Net worth and monthly cash flow](02-dashboard.md), [BR-03 Income to commitment mapping](03-income-allocation.md), [BR-04 Calendar and reminders](04-calendar-reminders.md), [BR-05 Verified document imports](05-verified-imports.md), [BR-08 Baseline financial digital twin](08-baseline-digital-twin.md), [BR-11 Joint records and change history](11-joint-records.md).

## Open decisions

- Confirm which additional instrument types should have their own manual entry labels in Milestone 1. Candidates include ETFs and index funds, government and corporate bonds, Treasury bills, Sovereign Gold Bonds, REITs and InvITs, and post office schemes such as NSC, KVP, SCSS and Sukanya Samriddhi. Use the existing custom entry for candidates before dedicated coverage is agreed. Confirm the scope separately for derivatives, unlisted equity, PMS and AIFs.
- Confirm which additional liabilities should have their own manual entry labels. Candidates include education and two-wheeler loans, loans against securities or deposits, buy now pay later, overdrafts, credit lines, informal loans, amounts already due for taxes or bills, and called guarantees. Record any uncalled guarantee separately as contingent exposure. Confirm which instruments need generated schedules and verified calculation rules.

Confirm minimum fields and which products require generated schedules. The current loan assumption is user-entered amounts, balances and dates.

### Insurance types · US-01-01 extension

In My money, Entry and linked asset costs, retain the six existing insurance choices and group the new options as follows.

| Group | Policy types |
| --- | --- |
| Investment-linked | ULIP, endowment plan, money-back plan, child plan |
| Health | Family floater, critical illness, super top-up, personal accident |
| Retirement | Pension policy, annuity policy |
| Asset protection | Travel, jewellery, gadget and commercial property insurance |
| Liability protection | Home loan protection, credit insurance, professional indemnity |

Preserve the type across edits. Document AI can propose the same types for review. Premiums remain expenses. Choosing a policy does not create an investment balance, pension income or loan.
