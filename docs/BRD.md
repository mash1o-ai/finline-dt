# FinLife Business Requirements

**Working draft v0.1 · 4 December 2026**

FinLife is a proposed read-only personal finance platform for people in India who manage income, assets and obligations across multiple providers. It will show what they own and owe, how upcoming bills are funded, and how their financial position could change under different assumptions. The long-term differentiator is a financial digital twin that uses the same verified records and deterministic calculations as the dashboard.

# Business objectives

- Give users one view of net worth, cash flow and upcoming commitments.

- Help users identify funding gaps ahead of due dates and see when obligations end.

- Reduce manual entry over time while keeping users in control of sensitive records and corrections.

- Validate whether cash flow mapping and scenario planning drive repeat use and willingness to pay.

# Proposed first release

Start with an INR web experience for one person. Support manual records for bank balances, income, loans, subscriptions, basic investment balances and contributions, and recurring living expenses. Provide a dashboard, payment reminders, a forward calendar and income-to-obligation mapping. Launch as a read-only financial management service. Payment execution, custody and automated investment recommendations are outside the proposed product scope.

Extend the data model to cover property, vehicles, credit cards, insurance, savings schemes such as PPF and chit funds, and goal tracking. Add document ingestion and scenario planning in subsequent releases. Family accounts, mobile apps and regulated integrations follow validation of the core experience.

# Business requirements

| ID | Requirement | Acceptance example |
| --- | --- | --- |
| BR-01 | Maintain a unified register of assets, liabilities, income and commitments with dates, status and source. | Editing a loan balance updates liabilities and net worth. A closed loan stops generating future EMIs. |
| BR-02 | Show net worth, monthly inflow and outflow, surplus and passive income with drill-down. | ₹38,50,000 in assets and ₹13,65,000 in liabilities produce ₹24,85,000 net worth. ₹95,000 inflow less ₹62,400 outflow produces ₹32,600 surplus. Passive income is identified within total inflow. |
| BR-03 | Allocate income streams to commitments and surface shortfalls by due date. | When ₹5,000 of FD interest is available before an ₹8,000 chit fund payment, the system shows ₹3,000 still required. Income arriving after the due date does not cover it. |
| BR-04 | Forecast dated commitments, reminders and maturity events. | The calendar shows upcoming EMIs and SIPs, then removes future scheduled EMIs after closure. FD maturity identifies principal released separately from interest earned. |
| BR-05 | Extract, classify and deduplicate supported uploaded statements with user review before posting. | A loan statement produces reviewable principal, rate, EMI, tenure and outstanding balance with source references. Re-uploading the same statement does not create a second loan. |
| BR-06 | Run independent financial scenarios against a dated baseline with visible assumptions. | A six-month salary interruption shows the first projected cash shortfall and leaves the baseline records intact. Identical inputs and calculation versions produce identical results. |
| BR-07 | Explain financial projections using verified records and calculation outputs. | An assistant can explain a debt-free date by citing the relevant schedules and assumptions. Missing inputs are surfaced in the answer. |

# Calculation and data rules

- Use decimal currency arithmetic, explicit rounding, dated balances and reproducible calculation inputs. Distinguish confirmed records from estimates and scenario assumptions.

- Track assets and liabilities as balances and cash flow as dated events. Treat internal transfers and released principal separately from earned income. Investment contributions reduce spendable cash and can increase investment assets.

- Support due-date ordering, partial allocations and review of exceptional cash flows. Prevent the same funds from covering multiple commitments beyond their available amount.

- Show projection assumptions and data freshness. Use the deterministic engine for job loss, car affordability, early repayment, interest-rate changes, debt-free dates and retirement scenarios.

# Privacy and integrations

- Require authentication and user-level access controls. Encrypt financial records and documents in transit and at rest. Define retention, account deletion, export and audit requirements before launch.

- Collect only data required for the enabled workflow. For imported statements, keep source provenance and allow the user to correct extracted values. Keep sensitive financial contents out of routine logs.

- Evaluate email and SMS access against platform rules. Pursue India’s Account Aggregator ecosystem through eligible partners subject to consent, regulatory review and commercial feasibility.

# Commercial hypotheses and success measures

Proposed tiers include Free at ₹0 for manual tracking and basic cash flow, Pro at ₹149 per month for extraction and simulations, Family at ₹299 per month for shared finances, and custom Enterprise pricing. At one million users and 5% paying ₹149 per month for 12 months, illustrative gross annual subscription revenue is ₹8.94 crore before expenses and taxes.

Track activation as users who create an income stream, record a recurring obligation and see their first forecast. Track mapping adoption, four-week return rate, forecast accuracy against confirmed events, extraction correction rate and paid conversion. Establish baselines and targets during product validation.

# Delivery and open decisions

Sequence delivery from the financial foundation to cash flow mapping and calendar, then verified automation, then the digital twin and assistant. The concept’s two-week phase estimates are planning assumptions. Its proposed stack is Next.js and TypeScript, FastAPI and Python, PostgreSQL, Celery and Redis, Supabase Auth, encrypted object storage, Docker, Pytest and Playwright. React Native is a later mobile option. Keep extraction providers replaceable and calculations independent of AI.

- Confirm the initial customer segment and the first financial products whose schedules and balances must be modelled.

- Decide the initial forecast horizon, minimum record requirements and default rules for unallocated income and competing due dates.

- Validate statement formats, privacy and retention policy, pricing, and the scope of compliance and security review.

- Agree launch metrics and release criteria before committing to delivery dates.
