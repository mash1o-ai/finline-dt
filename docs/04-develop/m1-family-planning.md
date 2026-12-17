# M1 joint records and family planning

Select an accepted family to open **Family planning**. An administrator can create a shared account, asset, liability, bill or goal. An invited account must accept before it can view the plan.

## Joint records

- Administrators enter a canonical joint balance and its observation date. Each member can explicitly link an eligible item from their own inventory when both records describe the same holding. A link contributes no private balance, label, notes or activity to the plan. Each joint record contributes its canonical amount once, regardless of link count. Joint totals cover these records. Visibility-only grants remain available through the existing shared items view.
- Administrators record ownership shares to two decimal places, with a maximum of 100% combined. Edit permission is a separate setting. Administrators and delegated editors can amend a joint balance. A shared bill can refer to a joint record and assign an active member as payer, without changing that member's ownership. One bill can use a given joint record and due date.
- Change history records shared edits, editor and date. A stale edit or payment request is rejected. The payer or an administrator can record a bill payment once, without moving funds or changing a personal ledger.

## Contributions and departure

- Members declare an amount and expected date without entering an income record or funding source. They can withdraw an open pledge. The assigned payer or an administrator can mark a pledged contribution as received. A pledge whose date has passed or falls after the bill or goal due date is excluded from projected coverage. The app is a record of members' declarations and confirmations.
- Received and projected gaps use only the relevant plan record's funding. If a bill also has a recorded payment, coverage treats recorded payments as using the same pool to avoid counting a receipt and its payment twice. The receipt gap uses the larger of payments and receipts, and the projected gap uses the larger of payments and receipts plus eligible pledges. Separately sharing a savings balance has no funding effect.
- Departure removes plan access, clears payer assignments, withdraws outstanding pledges, and removes private links and editing rights. Shared records, received contributions and recorded payments stay with the family. Previously recorded ownership remains on the shared record until an administrator reduces or reallocates it. Rejoining does not restore links, pledges, or edit permission.

The owner-scoped API sits at `/api/v1/families/{id}/planning`. Migration `0007` adds five planning tables. The [acceptance cases](../../tests/test_family_planning_acceptance.py) cover canonical totals, edit rights, source privacy and shared funding. The [offline browser flow](../../frontend/tests/family-planning.spec.ts) checks payment coverage from a received contribution and an eligible pledge. The family dashboard and cross-view reporting are planned in slice 7.
