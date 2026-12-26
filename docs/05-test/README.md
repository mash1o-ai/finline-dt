# Test

The [M3 P0 test guide](../04-develop/m3-p0.md#repeatable-checks) maps processing preferences, hosted consent, model replay and keyboard workflows to automated checks. The [Evidence Pack](../CODEX-EVIDENCE-PACK.md) records results and remaining release checks.

The [M2 test matrix](TDD.md#m2-story-acceptance-matrix) maps all 24 planned stories to their expected outcomes. Use the [Swagger guide](../04-develop/m2-api.md) for contract review.
See [implemented M1 coverage and regression evidence](m1-validation.md) for the seven M1 slices.

M0 has [local results](../04-develop/m0-implementation-plan.md) and [signed-off CI evidence](../06-deliver/m0-signoff.md). Use the [setup and test commands](../04-develop/README.md#test-locations-and-commands) to repeat them. The [test design](TDD.md#m0-foundation-checks) defines the six foundation checks.

The [M0 browser walkthrough](m0-setup-walkthrough.md) includes offline results, six trace frames and a separate [rejected sign-in screenshot and log comparison](m0-setup-walkthrough.md#m0-05-rejected-sign-in).

Store the test plan, requirement-to-case mapping, synthetic data references, results, defect log, and user acceptance evidence here. Cover financial correctness, family permissions, access revocation, and the main end-to-end workflows.

Record passed and failed checks, disposition of release-blocking defects, and the release recommendation before delivery.

## Automated validation gate

The [completion tracker](../02-plan/completion-tracker.csv) lists 66 planned M1 and M2 cases. The tracker records which cases have registered executable tests. Use synthetic data and record reproducible checks for each story.

Run `git config core.hooksPath .githooks` in each checkout to enable the local commit hook. It validates the staged snapshot. Install the locked backend development dependencies with `(cd backend && uv sync --locked)`. Run `backend/.venv/bin/python scripts/validate_features.py` from the root for the same feature checks against the working tree. GitHub Actions defines separate [feature validation](../../.github/workflows/feature-validation.yml) and [M0 application](../../.github/workflows/foundation.yml) workflows. Review both results before merging. The [required merge check](../06-deliver/ci-cd-devops.md) remains unenforced.

As features are implemented, register each executable check in `automation_test` using its dotted `unittest` method under `tests`, such as `tests.test_forecast.ForecastTest.test_gap`. Use a unittest method to drive integration or browser checks where needed. The gate reruns every registered test and rejects failed, skipped, or missing tests. Mark a story Complete only with a test selector and a link or reference to completion evidence.
