# Family group and shared planning

**BR-09 · First release · Frozen planning baseline v0.6**

[Feature index](README.md) · [Business requirements](../BRD.md#business-requirements)

## Business outcome

Help family members coordinate shared commitments and goals with their own sign-ins and voluntary financial disclosures.

## Requirements

- Deliver initial invitations inside FinLife to a specific existing local account. Accept only from that signed-in account and enforce expiry, revocation and single use without email or SMS delivery.

- Start shared planning with a bill, an assigned payer and multiple contributions. Distinguish pledged, received and withdrawn contributions. Sharing a balance for visibility does not designate it for bill funding. Count money already included in designated group cash only once.
- Support invitations, acceptance, membership management and departure. Start with invited adults as the proposed eligibility rule.
- Track shared bills and goals, including payer, dates, target amounts, planned contributions and progress.
- Allow members to declare a contribution amount and schedule separately from personal records. Forecast gaps by due date with authorized inputs.
- Show family net worth based on explicitly shared records and count joint records once. Resolve changes in membership and editing authority according to the agreed continuity rules.

## Acceptance criteria

- On a ₹45,000 bill with ₹20,000 received and ₹15,000 pledged before the due date, report ₹20,000 received, a ₹25,000 gap on received funds, and a ₹10,000 projected gap. A shared savings balance designated for visibility only does not reduce either gap.
- For a ₹45,000 bill due on the 5th with ₹20,000 and ₹15,000 pledged before then, show a ₹10,000 gap without exposing either funding source.
- An invited user cannot open a shared plan before accepting. After leaving, they lose access to the plan and their private records remain private.

## Feature relationships

**Depends on** [BR-03 Income to commitment mapping](03-income-allocation.md), [BR-04 Calendar and reminders](04-calendar-reminders.md), [BR-08 Baseline financial digital twin](08-baseline-digital-twin.md), [BR-10 Item privacy and sharing](10-item-privacy.md), [BR-11 Joint records and change history](11-joint-records.md), [BR-12 Account and data controls](12-account-data-controls.md).

**Supports** [BR-02 Individual and Family Dashboards](02-dashboard.md).

## Open decisions

Validate onboarding that accepts a contribution without asking for a salary record or bank account.

Confirm adult-only membership, treatment of dependents, and ownership and continuity for shared plans and obligations.
