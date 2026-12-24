# M2 user stories

See [M3 proposed stories](m3-user-stories.md) for follow-on work. The M2 acceptance scope below remains unchanged.

The [tracker](completion-tracker.csv) owns target dates, status, acceptance steps and automation. This reading view groups the same 24 stories in [build order](../04-develop/m2-implementation-plan.md#build-order). Each US identifier maps to the TC with the same digits in the [test matrix](../05-test/TDD.md#m2-story-acceptance-matrix).

## 1 · [Verified document imports](../01-requirements-gathering/features/05-verified-imports.md)

- **US-05-03** As a FinLife user, I want to save a document against a specific instrument.
- **US-05-04** As a FinLife user, I want to keep documents private on shared instruments.
- **US-05-01** As a FinLife user, I want to review and confirm statement fields.
- **US-05-05** As a FinLife user, I want to review extracted fields after upload.
- **US-05-02** As a FinLife user, I want to avoid duplicate or overdue updates.

## 2 · [Scenario simulator](../01-requirements-gathering/features/06-scenario-simulator.md)

- **US-06-01** As a FinLife user, I want to compare an income interruption.
- **US-06-02** As a FinLife user, I want to compare a new recurring expense.

## 3 · [User-configurable AI models](../01-requirements-gathering/features/14-ai-model-settings.md)

- **US-14-01** As a FinLife user, I want to choose a model.
- **US-14-02** As a FinLife user, I want to control hosted disclosure.
- **US-14-03** As a FinLife user, I want to protect private family inputs.

## 4 · [Document analysis with retrieval and citations](../01-requirements-gathering/features/13-document-rag.md)

- **US-13-03** As a FinLife user, I want to see incomplete indexing.
- **US-13-01** As a FinLife user, I want to ask about an uploaded statement.
- **US-13-02** As a FinLife user, I want to keep documents private during family analysis.

## 5 · [Automatic equity and REIT pricing](../01-requirements-gathering/features/15-market-pricing.md)

- **US-15-02** As a FinLife user, I want to keep listing and offline data accurate.
- **US-15-01** As a FinLife user, I want to refresh investment value.

## 6 · [Financial assistant](../01-requirements-gathering/features/07-financial-assistant.md)

- **US-07-01** As a FinLife user, I want to explain a projection from its inputs.
- **US-07-02** As a FinLife user, I want to keep private records out of explanations.
- **US-07-03** As a FinLife user, I want to read news relevant to my recorded investments.
- **US-07-04** As a FinLife user, I want to read relevant loan news without sharing private details.
- **US-07-05** As a FinLife user, I want to compare options against my cash buffer.
- **US-07-06** As a FinLife user, I want to know when evidence is incomplete.

## 7 · [In-app support tickets](../01-requirements-gathering/features/16-in-app-support.md)

- **US-16-02** As a FinLife user, I want to keep support messages and internal notes private.
- **US-16-03** As a FinLife user, I want to send diagnostics without granting access to financial records.
- **US-16-01** As a FinLife user, I want to report and resolve an issue inside FinLife.

## Document workflow stories

These are acceptance scenarios under existing BR-05 stories. The repository, consent and retry checks apply across workflows. See [worked test cases](../05-test/TDD.md#document-workflow-checks) and the [API guide](../04-develop/m2-api.md#document-plans-and-card-rewards).

| Parent | As a user, I want to… | Acceptance boundary |
| --- | --- | --- |
| US-05-03 | Find a private receipt or policy months later. | Search filenames, filter by type and linked record, download original bytes and distinguish deleting a source from removing its confirmed effects. |
| US-05-02 | Refresh stock and bond positions from the same eCAS. | Review changed units and total INR value per ISIN. A rename keeps the same holding. A missing row never implies a sale. |
| US-05-01, US-05-05 | Reconcile salary, EPF, NPS, insurance and tax. | Correct extracted components, match an existing salary where possible and receive net pay once. Employer contributions remain separate. |
| US-05-05 | Budget for premiums over the payment term. | Confirm coverage, sum insured, frequency, first unpaid date and payment term. Review future replacements and protect settled entries. |
| US-05-05 | Choose between a paid purchase and financing. | Record the full expense once or settle only the down payment and schedule EMIs on the remaining principal. |
| US-05-03, US-05-05 | Remember when my warranty ends. | Attach a card to the same purchase or record expiry on the receipt. Show Calendar and personal Home reminders without another charge. |
| US-05-01, US-05-04 | Identify a credit card and look up its benefits privately. | Verify bank, product, network and optional balance. Require a separate user action for a public search. Never transmit statement contents or card numbers. |
| US-05-05 | Choose a card for a future purchase. | Save verified issuer terms, compare eligible net savings for the date, merchant or category and EMI choice, and leave the ledger unchanged. |
