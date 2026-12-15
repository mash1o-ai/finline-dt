# Test

**Status:** Upcoming. See the [test design and test-driven development guide](TDD.md) for fixtures, milestone checks and test evidence.

Store the test plan, requirement-to-case mapping, synthetic data references, results, defect log, and user acceptance evidence here. Cover financial correctness, family permissions, access revocation, and the main end-to-end workflows.

Record passed and failed checks, disposition of release-blocking defects, and the release recommendation before delivery.

## Automated validation gate

The [completion tracker](../02-plan/completion-tracker.csv) is the initial test-case register. Application test execution is pending implementation. Use synthetic data and record reproducible checks for each story.

Run `git config core.hooksPath .githooks` in each checkout to enable the local commit hook. It validates the staged snapshot. Run `python3 scripts/validate_features.py` directly for the same feature checks against the working tree. GitHub Actions runs Feature validation on pushes and pull requests. A required status check on the protected branch is the server-side merge gate.

As features are implemented, register each executable check in `automation_test` using its dotted `unittest` method under `tests`, such as `tests.test_forecast.ForecastTest.test_gap`. Use a unittest method to drive integration or browser checks where needed. The gate reruns every registered test and rejects failed, skipped, or missing tests. Mark a story Complete only with a test selector and a link or reference to completion evidence.
