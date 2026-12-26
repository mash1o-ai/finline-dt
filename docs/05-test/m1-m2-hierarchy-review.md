# M1 and M2 hierarchy review

Browser checks ran against the built frontend and an isolated database with synthetic data. Screen review covered 375, 768 and 1366 px. The keyboard test covered 320 px with enlarged text. The phone header fits ten navigation targets in two rows at 375 px.

| Slice | Browser coverage |
| --- | --- |
| M1 accounts and membership | Sign in, isolation, invitation acceptance, admin transfer, leave and sign out across tabs |
| M1 manual inventory | Property valuation history, linked loans and upkeep, and private or explicitly shared records |
| M1 calendar and income allocation | Reminders, allocation, partial payments and closing a commitment |
| M1 forecast and rates | Dated gaps, horizon controls and revised loan rates in the calendar and forecast |
| M1 personal dashboard | Charts, recurring bills, rent posted under its asset, and cash-flow CSV |
| M1 joint planning | Received contributions, pledges and shared household branches |
| M1 family dashboard and account controls | Share and revoke a record in the map, local deletion, demo reset and restore |
| M2 documents | Linked statements, reviewed CAS holdings and payslip contributions on the map, and receipt and warranty workflows |
| M2 simulation | Two what-if templates and clearing their results |
| M2 model settings | Activate profiles, decline consent and revoke access |
| M2 document retrieval | Page citations, unavailable fields and reviewed AI-extracted records |
| M2 market pricing | Confirm a REIT valuation on the map and handle an unavailable quote offline |
| M2 assistant and news | Forecast explanations, shared funding, scoped corrections, plan comparison and unavailable news |
| M2 support | Requester and operator workflows, private notes and reopening |

All 29 Playwright tests, three frontend unit tests and 34 backend pytest tests passed. The API check observed 1,298 responses and verified 118 operations. Coverage includes local and simulated provider paths. Live external providers and hosted retention are outside this run.

[Browser tests](../../frontend/tests) · [M2 story acceptance matrix](TDD.md#m2-story-acceptance-matrix)
