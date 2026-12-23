# User-configurable AI models

**BR-14 · Milestone 2 · Frozen planning baseline v0.6**

**Local M2 scope · 23 December 2026.** Brief and Detailed use local templates with one-time scoped authorization. The hosted demo declines processing. Optional public card search uses a separate action, sends no financial context and grants no model access. See the [M2 user stories](../../02-plan/m2-user-stories.md).

## Requirements

- Provide per-user settings to add, test, switch, disable or remove compatible model profiles. Identify the adapter, model and local or hosted runtime. Use synthetic data for connectivity checks before sending financial records.
- Support optional local model analysis. Hosted processing is opt-in and requires explicit permission for the provider and selected data scope. Protect credentials and avoid automatic hosted fallback.
- Let users select authorized documents, records or snapshots. Apply current family and record-level permissions. Use deterministic results for calculations and identify the selected model and evidence in the answer.
- Keep the app and core offline workflows usable without model settings. Model output leaves records and policies unchanged.

## Acceptance criteria

- Run the same authorized snapshot using two compatible profiles. Show the active model and preserve deterministic forecast totals.
- Select a hosted profile and decline financial data sharing. Send no financial context or excerpts and use no hosted fallback.
- Analyze a family forecast with a disclosed pledge backed by a private account. Include the shared pledge and exclude the private account.

## Open decisions

Confirm adapters, supported local runtimes, endpoint controls and consent retention.
