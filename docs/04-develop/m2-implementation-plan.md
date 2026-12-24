# M2 implementation plan

**Planning baseline · 22 December 2026** — `phase-2-intelligence` inherits [M1 closure f8f7959](../06-deliver/m1-ui-approval.md) by fast-forward from `ce99f8c`. The seven features cover all 24 M2 stories in the [tracker](../02-plan/completion-tracker.csv). Implementation authorized. Slice 1 is in local testing with synthetic files. Keep the five stories in progress until schedule review, retention and release checks are accepted. Slice 2 is in local verification. The personal six-month simulator runs beside Forecast using a read-only snapshot. See the [scenario API](m2-api.md#personal-what-if-comparison). Slice 3 is in local verification with two offline summary profiles and a hosted refusal demo. Slice 4 is in local verification with owner-only offline document questions and citations. Slice 5 is in local verification with [local pricing](m2-api.md#stock-and-reit-pricing). Slice 6 is in local verification with the [guided assistant](m2-api.md#slice-6--guided-assistant). Slice 7 is in local verification with [Help and Support](m2-api.md#slice-7--help-and-support). All seven pilots still require release review.

Use the [feature dependencies](../01-requirements-gathering/features/README.md), [HLD](../03-design/HLD.md#m2-architecture), [LLD](../03-design/foundation-lld.md#m2-module-design), [test design](../05-test/TDD.md#m2-story-acceptance-matrix) and [Swagger proposal](../03-design/m2-openapi.yaml) together. The [API guide](m2-api.md) explains how to review the proposal offline.

### Payroll extension · 23 December 2026

BR-05 and BR-13 now support [payslip review](m2-api.md#payslip-review) alongside the existing balance import and read-only questions. Verify each payroll component with its source, reconcile gross and net, and post the receipt and linked records atomically. Keep withheld contributions outside the cash ledger. Validate retry, record ownership, duplicate salary dates and existing salary settlement before sign-off.

## Build order

**Document enhancements · 23 December 2026.** [Workflow stories](../02-plan/m2-user-stories.md#document-workflow-stories) extend slice 1 through migration 0015. Verify the repository and eCAS reconciliation, payroll, premium replacements, cash and EMI purchases, warranty reminders and user-reviewed card comparisons. Offer discovery is independent of the planned market and advisor integrations. Keep external searches disabled for automated checks and use a simulated provider. See the [live contracts](m2-api.md#document-plans-and-card-rewards) and [test design](../05-test/TDD.md#document-workflow-checks).

| Slice | Stories in build order | Depends on | Demonstration required to exit |
| --- | --- | --- | --- |
| 1 · [Documents and verified imports](../01-requirements-gathering/features/05-verified-imports.md) | US-05-03, US-05-04, US-05-01, US-05-05, US-05-02 | M1 instruments, ownership, schedules | From a loan, upload a private statement, show evidence and correct a missing field. Compare schedule changes before confirming. Retry and prove one financial effect. |
| 2 · [What if?](../01-requirements-gathering/features/06-scenario-simulator.md) | US-06-01, US-06-02 | M1 forecast, allocation, rules | Interrupt income for six months and add a recurring expense in separate runs. Compare dated gaps and minimum cash. Repeat and clear without changing M1. |
| 3 · [Model settings and consent](../01-requirements-gathering/features/14-ai-model-settings.md) | US-14-01, US-14-02, US-14-03 | M1 scoped snapshots | Switch between two offline profiles. Test with synthetic input, decline hosted use and verify zero outbound calls. |
| 4 · [Document retrieval](../01-requirements-gathering/features/13-document-rag.md) | US-13-03, US-13-01, US-13-02 | 1 and 3 | Index only readable pages, cite the EMI and flag unknown fees. Revoke access during an answer and withhold it. |
| 5 · [Equity and REIT prices](../01-requirements-gathering/features/15-market-pricing.md) | US-15-02, US-15-01 | M1 holdings and valuations | Confirm the listing and preserve manual valuation. Show price, age and currency. Retry offline without inventing a fresh quote. |
| 6 · [Assistant, advisor and news](../01-requirements-gathering/features/07-financial-assistant.md) | US-07-01, US-07-02, US-07-03, US-07-04, US-07-05, US-07-06 | 2, 3 and 4. Reuse 5 for listing identity | Explain a dashboard gap, match news privately and compare prepayment with retaining cash. Missing fees prevent a recommendation. No transaction or rate change. |
| 7 · [In-app support](../01-requirements-gathering/features/16-in-app-support.md) | US-16-02, US-16-03, US-16-01 | M1 sessions and request references | Use separate requester, operator and unrelated accounts. Submit once on retry, reply, notify, resolve and request reopening. Prove private notes stay restricted. |

### Scheduling and decisions

The critical dependencies are imports and model controls before retrieval, then retrieval and scenarios before advisor comparisons. Slices 2, 3, 5 and 7 can start independently of import work. News can use fixture listings while pricing access is reviewed. The first extraction flow uses a deterministic fixture parser so it can precede model settings.

Retain **1 January 2027** as the project target. Tracker dates of 25–30 December are estimates. The 29 December assistant estimate precedes its 30 December prerequisites. Do not report that sequence as feasible without capacity and integration evidence. Review capacity after the first vertical slice. If time is short, propose a smaller release for owner approval and keep unfinished stories open.

| Decision point | Responsible role | Default until resolved |
| --- | --- | --- |
| Before development | Product owner and engineering | Review scope, estimates, assignment, supported file formats and sizes, scenario horizons and prepayment assumptions. No development sign-off implied. |
| Before storing files or prompts | Security and data owner | Synthetic local files only. Confirm deletion, backups and restore for every derivative. Keep hosted US-12-03 blocked. |
| Before external calls | Product and security reviewers | Confirm model consent, secrets, provider terms, attribution, refresh and stale thresholds. Use local fixtures with networking disabled. |
| Before support rollout | Support owner | Confirm operator assignment, response targets, escalation, recovery, retention and reopen policy. Use separate synthetic operator accounts. |

## Per-slice delivery

1. Select the tracker case, define its forbidden side effects and write a failing acceptance test. Reconcile the proposed operation with the LLD before coding.
2. Add a backend-owned Alembic revision if needed, test a populated upgrade, implement service authorization and expose only working FastAPI routes. Exercise the React flow including empty, denied, retry and accessible keyboard states.
3. Compare served OpenAPI with the proposal. Add successful and denied examples to the contract audit. Run the M0/M1 gates and new regression cases. Record a passing selector, evidence and status in the tracker and regenerate the Linear export. Commit the reviewed slice and verify CI.
4. Before release, rehearse rollback, check document cleanup and consent revocation, rerun both Docker profiles and request product acceptance. Keep local acceptance distinct from hosted release.
