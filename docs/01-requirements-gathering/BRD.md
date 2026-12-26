# FinLife Business Requirements

**Frozen requirements baseline v0.6 · 13 December 2026 · Approved for planning**

**Planning update · 24 December 2026.** See the [M3 addendum](#m3-planning-addendum) and [ranked user stories](../02-plan/m3-user-stories.md).

**Approved planning addendum:** On 13 December 2026, the user added BR-16 in-app support tickets as a Milestone 2 enhancement. See [BR-16](features/16-in-app-support.md) for scope and acceptance criteria.

FinLife is a proposed read-only personal finance platform for people in India who manage finances across multiple providers. Each person has a private financial digital twin that connects what they earn, own, owe and need to pay. An invitation-only family group gives members a shared view of bills, contributions and goals using the information they choose to share.

# Business objectives

- Give users one view of net worth, cash flow and upcoming commitments.

- Help users identify funding gaps ahead of due dates and see when obligations end.

- Help family members plan shared commitments and goals while each person controls access to their financial records.

- Reduce manual entry over time while keeping users in control of sensitive records and corrections.

- Validate whether cash flow mapping and scenario planning drive repeat use and willingness to pay.

# Proposed first release

The initial local POC must run with zero service fees on an existing computer. Use free local tooling, app-managed accounts, local persistence and synthetic data. Setup can download free dependencies. Once installed, the complete local workflow and automated checks must run with outbound network access disabled, without cloud accounts, paid licenses, API keys or subscriptions. Later integrations are optional and must not block the local run.

Start with an India-first INR web experience. The proposed first release supports manual entry across the entire financial inventory below. Each person can see net worth, monthly cash flow, upcoming events, in-app reminders, and a proposed 90-day baseline forecast. Users can mark commitments paid, skipped or closed and assign specific income streams to them. FinLife is read-only with respect to financial institutions. Users can edit records in FinLife. Payment execution, custody and automated investment recommendations are outside the proposed scope.

The first release includes two dashboards. The Individual Dashboard shows the person's net worth, cash flow, upcoming commitments and forecast, including their private items. The Family Dashboard is available to accepted members of an invitation-only family group. It shows shared net worth, bills, goals, payer assignments, contributions and the household forecast using eligible shared information. Automatic imports, live balances, product-specific calculations, long-term simulations, mobile apps and regulated integrations follow in later releases.

## Financial inventory

Quick start collects a dated opening cash balance, an upcoming commitment and the next inflow if known. Show a forecast from the known inputs and identify missing information that could change it. Users can complete the rest of their inventory over time.

| Category | Proposed first-release coverage |
| --- | --- |
| Financial accounts | Savings, current and salary accounts, wallets and cash. Record owner, institution where applicable, balance and balance date. |
| Income and other receipts | Support recurring, irregular and one-off receipts, including fixed and variable earnings, benefits, support payments, refunds, reimbursements, and investment payouts. Capture expected and received dates and spendable amounts. Classify earnings and passive income separately from refunds, principal, transfers and financing. See [income streams and other receipts](features/01-financial-inventory.md#income-streams-and-other-receipts). |
| Investments and savings | Stocks, mutual funds and SIPs, FDs, RDs, gold, crypto, PPF, EPF, NPS and chit funds. Record value, contributions, payouts and maturity where applicable. |
| Liabilities | Credit cards and home, car, personal, gold and insurance policy loans. Record outstanding balance, payment due date, EMI or card minimum, expected closure and annual fees where applicable. |
| Other assets | Property, vehicles and other manually valued assets. Record ownership, value and valuation date. Link associated loans where applicable. |
| Insurance | Life, term, health and vehicle policies. Track premiums, renewal dates and any applicable surrender value. |
| Lifestyle subscriptions and expenses | Streaming, software, cloud storage, memberships, utilities, education, groceries and other household expenses. Track payer, amount, recurrence, renewal date and status where applicable. |
| Goals | Personal and shared retirement, home, travel, education and emergency fund goals. Record target amount, target date, planned contributions and progress. |

Allow a custom entry when a provider or financial product is missing from the available choices. Capture owner, source, status and applicable amounts and dates. Show when balances are stale or unavailable so users can tell which inputs are included in totals and forecasts.

Track [chit fund participation](features/01-financial-inventory.md#chit-funds) in the proposed first release, including contributions, a separately dated payout, and any instalments still due after the payout.

## Family planning and individual privacy

- Keep each personal item private by default. Let the owner see and change its visibility when adding or editing it, independently of other items in the same category. A private item appears in the owner's individual dashboard and forecast. Family admins manage invitations and membership. Membership and admin status confer no access to a member’s private records.
- Let owners share or stop sharing each personal item with their family group at any time. They can also declare a contribution amount and schedule separately. Contribution-only sharing excludes the underlying account, income source, balances and transactions.
- Show shared bills, payer assignments, goal progress, expected contributions and funding gaps. Build family net worth from shared records and identify it as such. Count a jointly owned record once even when multiple members link to it.
- Exclude private items and their amounts from family lists, totals, forecasts, reminders, exports and future assistant answers. When an owner stops sharing an item, remove it from family outputs and recalculate affected totals and forecasts. Keep the item in the owner's individual view. Apply the same access rules when membership changes.
- Define ownership, permitted editors and continuity rules for joint records, shared bills and goals when membership changes. Record who changed a shared record and when.

# Business requirements

See the [feature requirements and dependency index](features/README.md) for detailed requirements, acceptance criteria and open decisions for each BRD item.

| ID | Requirement | Acceptance example |
| --- | --- | --- |
| BR-01 | Maintain a unified register of assets, liabilities, income and commitments with dates, status and source. | Editing a loan balance updates liabilities and net worth. A closed loan stops generating future EMIs. |
| BR-02 | Provide separate Individual and Family Dashboards with authorized drill-down, including dedicated Investments and Liabilities views in the Individual Dashboard. | For the individual, ₹38,50,000 in assets and ₹13,65,000 in liabilities produce ₹24,85,000 net worth, and ₹95,000 income less ₹62,400 outflow produces ₹32,600 surplus. For the family, a ₹45,000 bill with ₹20,000 received and ₹15,000 pledged shows a ₹25,000 gap on received funds and a ₹10,000 projected gap. |
| BR-03 | Allocate income streams to commitments and surface shortfalls by due date. | When ₹5,000 of FD interest is available before an ₹8,000 chit fund payment, the system shows ₹3,000 still required. Income arriving after the due date does not cover it. |
| BR-04 | Forecast dated commitments, reminders and maturity events. | The calendar shows upcoming EMIs and SIPs, then removes future scheduled EMIs after closure. FD maturity identifies principal released separately from interest earned. |
| BR-05 | Provide a private [Documents page](features/documents-page.md). Require each saved document to link to exactly one instrument. Extract, classify and deduplicate supported statements with user review before posting. | A loan statement appears against the selected loan and produces reviewable fields with source references. An upload without an instrument cannot be saved. A repeat upload does not create a second loan. |
| BR-06 | Run independent financial scenarios against a dated baseline with visible assumptions. | A six-month salary interruption shows the first projected cash shortfall and leaves the baseline records intact. Identical inputs and calculation versions produce identical results. |
| BR-07 | Provide an [advisor chatbot](features/07-financial-assistant.md#advisor-chatbot) that explains and compares planning options using verified records, authorized RAG and the user-configured model. Explain projections and provide a private News Dashboard matched to the individual's recorded investments and liabilities. | An assistant cites the schedules behind a debt-free date. A relevant benchmark news article links to its publisher and leaves loan forecasts unchanged until an applicable rule or lender schedule is verified. |
| BR-08 | Build a 90-day baseline digital twin from dated financial records. | A deposit contributes to net worth before maturity. On maturity, its ₹1,00,000 principal becomes available cash and ₹5,000 in interest counts as income. An unknown deposit value is shown as missing and the affected total is marked incomplete. |
| BR-09 | Allow invited members to plan shared commitments and goals using explicit contributions. | A ₹45,000 bill due on the 5th has ₹20,000 and ₹15,000 in contributions due before then. The group sees a ₹10,000 gap without seeing either member’s income source. |
| BR-10 | Let owners control visibility per personal item and enforce it across individual and family outputs. | A member shares a ₹50,000 savings account and keeps a ₹20,000 deposit private. Both appear in their personal view. The family dashboard, totals and export include only the savings account. After the member stops sharing the account, the family total falls by ₹50,000 and the account stays in the member’s personal view. |
| BR-11 | Count shared accounts, assets and debts once in group totals and maintain edit accountability. | A jointly owned ₹10,00,000 asset linked by two members contributes ₹10,00,000 to shared net worth. An authorized value change identifies the editor and timestamp in history. |
| BR-12 | Support local sign-in, account-bound family invitations, record-level authorization, export and account deletion without external services in the initial release. | With network access disabled after setup and no API keys, two local users can sign in, accept an invite and share an item. A family admin cannot access another member’s private items. Account deletion follows the retention policy and ends access. |
| BR-13 | Provide [document analysis with retrieval and citations](features/13-document-rag.md). | Cite page 2, flag the missing fee, and leave the loan unchanged. |
| BR-14 | Provide [user-configurable ai models](features/14-ai-model-settings.md). | Show the active model and preserve deterministic forecast totals. |
| BR-15 | Provide [automatic equity and reit pricing](features/15-market-pricing.md). | Change the value from ₹7,000 to ₹7,200 and preserve units and cost basis. |
| BR-16 | Provide [in-app support tickets](features/16-in-app-support.md) with requester status, two-way replies and an authorized operator queue. | A signed-in user submits a ticket once, receives a reply and resolution in FinLife, and can see its history. Another family member cannot access it. |

BR-01 through BR-04 and BR-08 through BR-12 apply to the proposed first release. BR-05 through BR-07 and BR-13 through BR-16 cover later capabilities.

## Implementation candidates by milestone

| Milestone | Proposed scope |
| --- | --- |
| M1 · Foundation and family planning | Zero-fee offline POC with local sign-in and in-app family invitations. Manual tracking for accounts, income and other receipts, investments including chit funds, and liabilities. Individual and Family Dashboards with historical, current and forecast charts, plus individual Investments and Liabilities views. Cash flow allocation, calendar and reminders, item-level privacy, and an effective-dated calculation catalog for verified rules and lender schedule changes. |
| M2 · Imports, simulations and assistant | Private Documents page with one instrument link per saved document, verified extraction, RAG document analysis, configurable AI models, advisor chat, optional automatic equity and REIT pricing, scenario simulation, and a personal News Dashboard with optional feeds. Include in-app support tickets. Use local fixtures for any workflow that needs a provider during development or offline demonstrations. |

Coverage, target dates and acceptance evidence are tracked in the [completion tracker](../02-plan/completion-tracker.csv). Planning is active. Release commitments depend on capacity and the availability of applicable rules and data sources.

# Calculation and data rules

- Track loan rate and repayment changes from applicable policies, benchmarks, and lender notices. Resolve eligibility and the actual reset date through the versioned rule catalog and loan terms. Update future interest, instalments, maturity and forecast only as the applicable terms support. Preserve posted payments and prior projections. Label modelled schedules as estimates and use verified lender schedules for confirmed payments.

- Use an [effective-dated rule catalog](calculation-rules.md) for calculations that change by year, notification term or account opening date. Record jurisdiction, product, version, formula identifier, source, effective dates and review details. Expose which rule was used and flag dates without a verified rule. Government-specific calculations require confirmation of the official rates, eligibility and transition rules before use.

- Include charts on both dashboards for recorded history, the current financial position, and forecast cash flow. Date the current figures, distinguish projections from recorded values, and show when history is missing. Family charts use only eligible shared data, including when viewing historical periods after sharing has been revoked.

- Net worth is dated assets less liabilities. Available cash is the spendable balance at a point in time after eligible cash movements. Assigned funding is the portion reserved for a bill. Assignment creates no income or additional cash.
- Distinguish confirmed activity, expected events and missing inputs. Use opening balance dates and links between planned and actual activity to avoid replaying settled transactions. Pair transfers within the view and avoid counting a card purchase and its later settlement as two expenses.
- Show the first projected liquidity gap and any unallocated bill amount separately. The proposed ordering for competing assignments is earliest due date, then a stable order for ties, with an explicit user override. Until same-day availability is confirmed, do not show an ambiguous inflow as guaranteed coverage.
- Track payments per occurrence, including partial, overdue and cancelled amounts. Dismissing a reminder leaves its obligation in place. Closure stops future occurrences and preserves history.
- Offer a next-30-days view from the same proposed 90-day forecast. Include a “Why this amount?” explanation with authorized inputs, dates and assumptions.

- Use decimal currency arithmetic, explicit rounding, dated balances and reproducible calculation inputs. Distinguish confirmed records from estimates and scenario assumptions.

- Track assets and liabilities as balances and cash flow as dated events. Treat internal transfers and released principal separately from earned income. Investment contributions reduce spendable cash and can increase investment assets. Treat contributions between accounts within the same household view as internal transfers.

- Support due-date ordering, partial allocations and review of exceptional cash flows. Prevent the same funds from covering multiple commitments beyond their available amount.

- Show projection assumptions and data freshness. Use the deterministic engine for job loss, car affordability, early repayment, interest-rate changes, debt-free dates and retirement scenarios.

# Privacy and integrations

- Separate family visibility, ownership, editing rights and spending designation. Family net worth uses shared records. Bill funding uses pledged contributions or explicitly designated funds and counts each amount once. Show received contributions separately from pledges.
- Preview family visibility before sharing. Exclude related private data from family details and derived outputs. Recheck access when serving exports and after revocation. Explain the limits of revoking already downloaded copies. Agree joint record continuity and sole-admin succession before release.

- Require authentication and enforce access per record, membership and sharing choice. Encrypt financial records and documents in transit and at rest. Define retention, revocation, account deletion, export and audit requirements before launch.

- Collect only data required for the enabled workflow. For imported statements, keep source provenance and allow the user to correct extracted values. Keep sensitive financial contents out of routine logs.

- Evaluate email and SMS access against platform rules. Pursue India’s Account Aggregator ecosystem through eligible partners subject to consent, regulatory review and commercial feasibility.

# Commercial hypotheses and success measures

Proposed tiers include Free at ₹0 for manual tracking and basic cash flow, Pro at ₹149 per month for extraction and simulations, Family at ₹299 per month for shared finances, and custom Enterprise pricing. At one million users and 5% paying ₹149 per month for 12 months, illustrative gross annual subscription revenue is ₹8.94 crore before expenses and taxes.

Measure time from first setup to a forecast that shows coverage or a gap from known inputs, whether users can explain the gap, and whether an invited member can contribute without sharing a private item. Track allocation adoption, four-week return rate, forecast accuracy against confirmed events, extraction correction rate and paid conversion. Establish baselines and targets during product validation.

## Ideas to validate

- Payday planner showing what is due before the next income date, what is covered and the amount still needed.
- Contribution-only family setup that accepts a pledge without asking for a salary or bank account.
- A prompt for the missing input that would improve a partial forecast, such as the date of the next EMI.
- A 30-day lifestyle renewal review showing the total and largest charge. Validate duplicate detection after imports provide sufficient evidence.

Use illustrative cases for validation, including FD interest funding a chit fund payment, late salary, joint ownership with different payer responsibilities, and revoking a shared account.

# Delivery and open decisions

The [SDLC roadmap](../README.md) sets out a proposed one-month delivery window. The [requirements review](requirements-review.md) records outstanding decisions that carry into planning.

Sequence the first release from the financial inventory and individual access controls to cash flow mapping, calendar and baseline forecasts, then family sharing and planning. Follow with verified automation, longer-term simulations and the assistant. The concept’s two-week phase estimates are planning assumptions. Evaluate free local web, backend and storage tooling during design. Keep optional hosted services out of the initial runtime and keep calculations independent of AI. Use local fixtures to exercise later provider integrations without paid credentials or live calls.

- Confirm the initial customer segment and which products need generated schedules beyond manually recorded events. The proposed loan default is user-entered EMIs, balances and end dates.

- Confirm the proposed 90-day forecast, minimum record fields and funding priority when obligations compete. Use in-app reminders for the offline POC. Consider email reminders only as a later optional integration.
- Approve the quick-start inputs and settle same-day cash availability, stale and missing balance handling, and the proposed month-end recurrence fallback.
- Confirm loan statements as the first import pilot and income interruption and a new recurring expense as the initial scenario templates.

- Confirm the proposed invited-adult membership model, with dependents represented through shared expenses and goals.

- Confirm that family net worth uses shared records only at launch. Using private balances in household totals can expose an individual balance by subtraction. Define management and departure rules for joint records and recurring commitments.

- Validate statement formats, privacy and retention policy, pricing, and the scope of compliance and security review.

- Agree launch metrics and release criteria before committing to delivery dates.

Implementation requires explicit approval of the first-release scope.


## M2 requirements coverage

**23 December 2026 implementation addendum.** The [M2 user stories](../02-plan/m2-user-stories.md) detail BR-05 extensions for a private repository, consolidated investments, payroll, insurance, purchase financing, warranties and card rewards. These refine existing acceptance criteria while preserving v0.6 and the original IDs. Only confirmed financial changes feed inventory, cash flows and projections. Document answers, offer comparisons and simulations remain read-only. The [pilot architecture](../03-design/HLD.md#implemented-m2-boundaries) distinguishes local behavior from release goals.

The [implementation plan](../04-develop/m2-implementation-plan.md) sequences all seven M2 requirements. The [test matrix](../05-test/TDD.md#m2-story-acceptance-matrix) and [OpenAPI draft](../03-design/m2-openapi.yaml) reference the same story IDs. The [completion tracker](../02-plan/completion-tracker.csv) owns acceptance status. All 24 stories map to the existing Linear backlog. See the tracker for implementation progress.

| Requirement | Linear issues in story order |
| --- | --- |
| BR-05 · Verified document imports | [M-49](https://linear.app/m-codex/issue/M-49), [M-50](https://linear.app/m-codex/issue/M-50), [M-52](https://linear.app/m-codex/issue/M-52), [M-57](https://linear.app/m-codex/issue/M-57), [M-56](https://linear.app/m-codex/issue/M-56) |
| BR-06 · Scenario simulator | [M-64](https://linear.app/m-codex/issue/M-64), [M-65](https://linear.app/m-codex/issue/M-65) |
| BR-07 · Financial assistant | [M-67](https://linear.app/m-codex/issue/M-67), [M-66](https://linear.app/m-codex/issue/M-66), [M-63](https://linear.app/m-codex/issue/M-63), [M-61](https://linear.app/m-codex/issue/M-61), [M-62](https://linear.app/m-codex/issue/M-62), [M-68](https://linear.app/m-codex/issue/M-68) |
| BR-13 · Document analysis with retrieval and citations | [M-60](https://linear.app/m-codex/issue/M-60), [M-59](https://linear.app/m-codex/issue/M-59), [M-58](https://linear.app/m-codex/issue/M-58) |
| BR-14 · User-configurable AI models | [M-54](https://linear.app/m-codex/issue/M-54), [M-55](https://linear.app/m-codex/issue/M-55), [M-48](https://linear.app/m-codex/issue/M-48) |
| BR-15 · Automatic equity and REIT pricing | [M-69](https://linear.app/m-codex/issue/M-69), [M-72](https://linear.app/m-codex/issue/M-72) |
| BR-16 · In-app support tickets | [M-73](https://linear.app/m-codex/issue/M-73), [M-70](https://linear.app/m-codex/issue/M-70), [M-71](https://linear.app/m-codex/issue/M-71) |

## M3 planning addendum

**Financial intelligence and personalization · Local evaluation.** All [38 M3 stories](../02-plan/m3-user-stories.md) have local workflows. Release review remains open. The [delivery plan](../02-plan/README.md) preserves the M1 and M2 baseline and tracks M4 separately.

### Business outcome

Help a person build a reliable financial picture with less typing, understand what changed and test decisions before committing money. The first journey should take someone from a payslip and a few sentences to a reviewed monthly plan. A weekly review should then explain a shortfall, show its supporting records and offer a reversible simulation. Family members see only the portion each owner permits.

**Continuity.** M1 remains the source of dated balances, schedules, permissions, allocations and effective-dated rules. M2 provides reviewed imports, six-month personal comparisons, offline profiles, single-file citations, price observations, guided explanations and private support. M3 extends the [M2 pilots](../04-develop/m2-api.md). Local feeds, templates and synthetic tests provide no evidence of approved live feeds, hosted AI, general OCR or production readiness.

### Proposed scope and dependencies

The slice column gives the proposed sequence. Priority describes user value. Each row maps to two user stories in the [backlog](../02-plan/m3-user-stories.md). M3.0 also has two prerequisite stories.

| ID | Capability and required outcome | Slice | Priority | Existing BR dependencies |
| --- | --- | --- | --- | --- |
| M3-01 | Guided onboarding and universal entry. Choose conversation, document or manual entry and review one combined draft. | M3.1 | Essential | BR-01, BR-04, BR-05, BR-14 |
| M3-02 | Intelligent inbox. Classify mixed documents, identify uncertain fields and propose linked records with page evidence. | M3.2 | Essential | BR-05, BR-13, BR-14 |
| M3-03 | Conversational assistant. Answer follow-ups about changes in cash, debt and net worth using authorized dated records. | M3.3 | Essential | BR-02, BR-07, BR-10, BR-13, BR-14 |
| M3-04 | Financial health. Explain each indicator and show where missing or stale data weakens the assessment. | M3.4 | Essential | BR-01, BR-02, BR-08 |
| M3-05 | Proactive monitoring. Prioritize upcoming risks in a weekly review with adjustable reminders and what-if actions. | M3.4 | Essential | BR-03, BR-04, BR-06, BR-07 |
| M3-06 | Purchase planning. Compare cash, card, EMI and delayed purchase against the user's reserve and goals. | M3.5 | Essential | BR-01, BR-04, BR-05, BR-06, BR-07 |
| M3-07 | Long-term digital twin. Combine life events, compare assumptions and expose uncertainty over multiple horizons. | M3.6 | Essential | BR-03, BR-06, BR-08, BR-15 |
| M3-08 | Financial reports. Generate accessible monthly and annual narratives from reconciled results and allow scoped export. | M3.7 | High | BR-02, BR-07, BR-10, BR-12 |
| M3-09 | India tax planning. Compare applicable regimes using verified financial-year rules and highlight missing evidence. | M3.5 | High | BR-01, BR-05, BR-08, BR-13 |
| M3-10 | Insurance intelligence. Identify potential gaps, overlaps, exclusions, renewal dates and premium obligations. | M3.5 | High | BR-01, BR-04, BR-05, BR-13 |
| M3-11 | Loan optimization. Compare prepayment, tenure changes and refinancing after fees and rate resets. | M3.5 | High | BR-04, BR-06, BR-07, BR-08 |
| M3-12 | Family planning. Compare shared goals and contributions without revealing private funding sources or counting joint holdings twice. | M3.7 | High | BR-02, BR-09, BR-10, BR-11 |
| M3-13 | Reconciliation. Match statements, receipts, transactions and recurring events while preserving an auditable correction path. | M3.2 | High | BR-01, BR-04, BR-05 |
| M3-14 | Multilingual and voice interaction. Confirm recognized amounts, dates and meaning in the user's language. | M3.7 | High | BR-01, BR-07, BR-14 |
| M3-15 | Financial education. Explain concepts with optional, permission-checked examples and clear assumptions. | M3.3 | Medium | BR-07, BR-10, BR-13 |
| M3-16 | Emergency and nominee register. Track missing information and prepare an explicitly scoped checklist. | M3.7 | Medium | BR-05, BR-09, BR-10, BR-12 |

### Decisions and safeguards across all slices

- **M3.0 prerequisite.** Keep manual workflows usable offline at zero subscription cost. AI is optional. Require explicit approval of provider, purpose, scope and data preview before any hosted processing. A failed local operation cannot silently switch providers. Compare candidate models on synthetic Indian financial examples before selection.
- **Financial authority.** AI proposes structured drafts and explains results. Only the existing authorized services can persist changes after review. Show additions, matches, corrections, schedule effects and shared visibility before confirmation. Reject stale drafts, prevent duplicate retries and retain correction history. No autonomous transactions, investment execution, tax filing or legal changes to beneficiaries.
- **Evidence and arithmetic.** Show the as-of date, sources, rule version and assumptions. Distinguish verified records, extracted candidates, estimates and unknowns. Use integer paise and exact decimal rates with the applicable rounding rules. Never infer a zero fee, current price, FX rate or guaranteed return. News cannot change a rule or contract. Follow the [calculation register](calculation-rules.md).
- **Privacy.** Enforce ownership and item grants before retrieval and again before display, export or confirmation. Clear private context on scope changes. Treat uploads as untrusted data. Never expose financial data to support, feedback or analytics by default. Audit model and prompt-template versions, scope, consent and outcome without retaining passwords, raw prompts or sensitive excerpts in logs. Hosted retention and restore remain gated by US-12-03.
- **Usability.** Test Home, My Money, Plan, Documents, Family and Ask FinLife as a simplified navigation proposal. Keep existing M1/M2 routes, detailed controls and Account support reachable. Offer plain-language summaries, large text, high contrast, keyboard access, screen-reader labels and table alternatives from the first slice. Voice is optional.
- **Advice boundary.** Compare options against a user-defined goal. Withhold rankings when a missing input could reverse the result. Label illustrative scenarios and direct regulated decisions to an appropriately qualified professional.

### Review and release criteria

Measure setup time and correction rate against manual entry, reconciled records per upload, missed duplicates, cited-answer accuracy, weekly review usefulness, and task completion for older users and assistive-technology users. Establish baselines with synthetic or consented sessions. Agree numeric product targets before scheduling. Any unauthorized disclosure, unconfirmed write, duplicate financial effect or unexplained calculation mismatch blocks release.

Before release, review M2 exit evidence and obtain M3 release approval. Resolve supported languages, document and device limits, model and feed licensing, tax source review, retention, reporting permissions, capacity and dates. The proposed first demonstration covers setup, document reconciliation, a cited explanation, a weekly review and a purchase comparison. Remaining scope can be scheduled independently after review.

## M4 planning addendum

**Business and self-employed financial management** is the next planned milestone. Users must be able to operate without salary, keep business and personal records private by default, and distinguish cash collected from revenue earned and profit. Reuse the existing settlement, forecast, document, access control and rule engines. No business access follows automatically from family membership.

The [eight feature requirements and acceptance cases](../02-plan/m4-user-stories.md) cover P0 record separation and settlement, P1 performance and decision support, and P2 Indian business taxation and multi-business reporting. This addendum preserves the M1–M3 baselines.
