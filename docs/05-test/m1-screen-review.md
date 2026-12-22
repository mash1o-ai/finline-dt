# M1 frontend review

Review basis: [six concepts](../03-design/FinLife-UI-concepts.pdf), [design pack](../03-design/ui-design-pack.md), [42 M1 stories](../02-plan/completion-tracker.csv) and [local acceptance boundary](../06-deliver/m1-signoff.md). The pack is a proposal. The sign-off and story tracker define the release scope.

## Frontend traceability

| Stories | Where users complete the task | Verification |
| --- | --- | --- |
| US-01-01–07 | My money and Entry. Private records, income, investments, insurance, goals, receipts, payout splits and chit events. | [Inventory](../../frontend/tests/inventory.spec.ts), [guided setup](../../frontend/tests/guided-cash.spec.ts) and [ledger cases](../../tests/test_inventory_acceptance.py) |
| US-02-01–10 | Home, family selector, history, Investments, Liabilities and Reports. Missing values remain distinct from zero. | [Individual](../../tests/test_dashboard_acceptance.py), [family](../../tests/test_family_dashboard_acceptance.py) and [screen review](../../frontend/tests/screens.spec.ts) |
| US-03-01–04, US-04-01–02 | Calendar and Family. Funding priority, remaining amounts, reminder dismissal and contribution preview. | [Calendar](../../frontend/tests/calendar.spec.ts) and [contributions](../../frontend/tests/family-planning.spec.ts) |
| US-08-01–08 | Forecast, Home and Loans. Partial forecasts, dated rules, lender revisions, interest and repayment schedules. | [Browser](../../frontend/tests/forecast.spec.ts) and [calculation tests](../../tests/test_forecast_acceptance.py) |
| US-09-01–02, US-10-01–02, US-11-01–02 | Family, My money sharing controls and family view. Includes joint ownership and change history. | [Membership](../../frontend/tests/families.spec.ts), [sharing](../../frontend/tests/inventory.spec.ts) and [joint records](../../frontend/src/FamilyPlanning.tsx) |
| US-12-01–05 | Sign in, Account, privacy controls, invitations, export and local deletion. Hosted deletion remains blocked. | [Access](../../frontend/tests/foundation.spec.ts), [local deletion](../../frontend/tests/retention.spec.ts), [container checks](../../backend/tests/container_smoke.py) |

This maps all stories to their implementation surfaces. Some acceptance checks exercise the API directly. The browser suite does not independently test every financial edge case.

## Screen review procedure

Review the [desktop](ui/m1-screen-desktop.jpg) and [phone](ui/m1-screen-mobile.jpg) contact sheets. Each shows the first viewport of 14 states, using synthetic data.

From the frontend directory, run `npm run build && UI_SHOTS=1 npm run test:browser` to save synthetic screenshots under the Playwright test output directory. The review checks desktop (1366 px) and phone (375 px) widths, uncaught page errors and visible alerts. The [keyboard walkthrough](m1-workflow-usability.md) separately exercises narrow screens with enlarged text.

- Sign-in, first use and Home follow the answer-first layout. A partial forecast indicates missing inputs. The personal chart uses dated steps and offers a table. Hover or tap the chart to inspect a date. Use the slider with touch or the arrow keys, Home and End to check recorded net worth and projected cash. Missing amounts remain unknown. The screen test verifies opening and closing cash across a scheduled bill.
- Individual history is on Home. Comparisons require complete consecutive months. A link opens dated entry. The separate Forecast page shows changes at event dates.
- Family scope replaces personal output. Member management is labelled for admins. The contribution preview is in Family planning.
- The monthly report uses an individual preview and ranked outflows. Family exports use Account. The dashboard scope selector applies to Home. My money remains personal. The individual report prints and exports from the loaded page without the proposed fresh authentication and server-side download checks. Reserve this preview for the offline POC. The PDF's proposed family report builder and M2 scenario comparison are outside the accepted baseline.
- The desktop sidebar and compact icon navigation expose all M1 destinations, including Loans and Entry. These additional destinations and the shared entry form differ from the four-link mobile sketch. The design uses local SVG charts and system fonts. Screenshots are review aids, not pixel-diff baselines or accessibility certification.

[Docker deployment instructions](../06-deliver/docker-postgresql.md) cover local HTTPS and account provisioning. Before hosted deployment, resolve US-12-03 and repeat the security and restore review.
