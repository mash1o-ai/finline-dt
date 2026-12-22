# M1 usability checks

Use a fresh local test database and fictional records. Keep passphrases, account names and financial details out of evidence logs.

## Automated checks

Run the production build, unit suite and browser suite from `frontend` with the local test server prerequisites installed.

| Workflow | Expected result | Test |
| --- | --- | --- |
| Sign in and move between pages | Keyboard sign-in, visible privacy control and accessible sign-out. At 320 CSS pixels and 200% root text size the nine main screens fit the page width. | [Foundation](../../frontend/tests/foundation.spec.ts) |
| Find payments | Calendar search and status filters narrow the list. Partial payments reduce only the matching amount. | [Forecast](../../frontend/tests/forecast.spec.ts) and [calendar](../../frontend/tests/calendar.spec.ts) |
| Plan a deposit, policy renewal or goal | A maturity adds cash, a premium reduces it and the goal retains its target. | [Guided setup](../../frontend/tests/guided-cash.spec.ts) |
| Share with family | Only selected records appear. Contributions remain distinct from promises. | [Inventory](../../frontend/tests/inventory.spec.ts) and [family planning](../../frontend/tests/family-planning.spec.ts) |
| Export and deletion | Export can be requested independently. Permanent deletion requires a separate action and confirmation. | [Foundation](../../frontend/tests/foundation.spec.ts) and [retention](../../frontend/tests/retention.spec.ts) |

## Moderated usability follow-up

Invite people with different ages, levels of financial experience and accessibility needs. Include keyboard, screen-reader and touch users. Ask them to complete each task without step-by-step guidance.

1. Record a ₹750 purchase and find it in a report.
2. Find the next insurance premium and explain whether it has been paid.
3. Check a shared family balance and explain which personal information remains private.
4. Find the export option, identify whose records it includes and return home.
5. Hide the amounts and sign out.

Record whether each task was completed without help, any accidental actions and labels participants misunderstood. Prioritize any accidental disclosure, incorrect amount or inability to exit. Automated checks alone cannot establish usability across age groups.
