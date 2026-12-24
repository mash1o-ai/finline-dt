# Financial assistant

**BR-07 · Later release · Frozen planning baseline v0.6**

[Feature index](README.md) · [Business requirements](../BRD.md#business-requirements)

**Local pilot · 24 December 2026.** The [guided assistant](../../04-develop/m2-api.md#slice-6--guided-assistant) supports individual and shared explanations, fixed-fee buffer comparisons with document citations, and permitted local news. Free-form financial advice, live feeds and loan repricing remain outside this pilot.

## Business outcome

Explain financial figures and projected events using the underlying calculations and records the user can access.

## Requirements

- Use the same calculation inputs and eligibility rules as the dashboard’s structured explanations. Conversational answers can expand on those explanations and link to authorized evidence.
- Explain balances, funding gaps and milestones by identifying calculation inputs, schedules, dates and assumptions.
- Show missing information when the requested result cannot be calculated with the available inputs.
- Support read-only insights about shortfalls, upcoming maturities and possible duplicate subscriptions. Preserve the distinction between an observed record and an inferred insight.
- Apply sharing rules to explanations and referenced data. Keep calculation results reproducible independently of AI.

## Advisor chatbot

Use the [user-selected model](14-ai-model-settings.md) with [authorized RAG](13-document-rag.md) and deterministic scenario results. Show the current scope and model. Compare options against the user's stated objective, cite document passages, and distinguish confirmed facts, unconfirmed extraction and estimates. Ask for missing inputs and avoid ranking options when the evidence cannot support a comparison. Keep chat read-only, with no automated transactions or regulated product recommendations. Apply current sharing rules to family context and obtain consent before hosted processing.

For a loan statement with a prepayment fee on page 3, compare prepaying with retaining a ₹50,000 cash buffer. Cite page 3, use the baseline and scenario figures to explain which option meets the goal, and leave records unchanged.

## Personal News Dashboard

- Show relevant investment and liability news in the Individual Dashboard. Match using reliable public identifiers or topics such as a ticker and exchange, issuer, fund, instrument type, lender, benchmark, or regulator. Include general instrument or policy news for custom records when a reliable topic match exists. Let users choose Investments or Liabilities and see why each article was matched.
- Evaluate permitted feeds from Yahoo Finance or Yahoo News, Google News, and mainstream publishers. Confirm access, licensing, attribution, and allowed caching or display before selecting providers. Show headline, original publisher, publication date, source link, and the matched topic. Combine duplicate coverage and show an empty or unavailable state when appropriate.
- Keep feed personalization private to the individual. Match against the person's holdings and liabilities within FinLife. Fetch public topics or identifiers without sending balances, account numbers, ownership details, or uploaded statements to news providers.
- Treat articles as informational context. Surface interest-rate and regulatory news with links to official announcements where available. Leave holdings, loan schedules, and forecasts unchanged unless a separate verified rule or lender update is applied under the [calculation requirements](../calculation-rules.md#loan-rate-resets).

## Acceptance criteria

- A user holding a specific exchange-listed security sees a correctly matched headline with its publisher, date, and original link. An unrelated security with the same symbol on another exchange does not generate a match.
- A user with a floating-rate loan can see related benchmark coverage without exposing the loan balance to the news provider or family members. The headline alone changes neither the applicable rate nor the next EMI.

- For the same snapshot and assumptions, the assistant and dashboard report the same funding gap and dates. An explanation in a family context excludes private sources and linked private values.
- For a projected debt-free date, show the schedules and assumptions that determine it. If a material balance is missing, identify the missing input.
- In a family conversation about a shortfall, explain the eligible shared commitments and declared contributions without exposing personal income, even when explicitly asked for it.

## Feature relationships

**Depends on** [BR-02 Net worth and monthly cash flow](02-dashboard.md), [BR-04 Calendar and reminders](04-calendar-reminders.md), [BR-06 Scenario simulator](06-scenario-simulator.md), [BR-08 Baseline financial digital twin](08-baseline-digital-twin.md), [BR-10 Item privacy and sharing](10-item-privacy.md).

## Open decisions

Confirm eligible news providers, publisher terms, launch categories, and refresh cadence. Phase 2 is proposed for news integration while Phase 1 covers the individual portfolio and loan views.

Confirm initial question types and which insights should generate alerts.
