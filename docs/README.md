# FinLife SDLC roadmap

The design is frozen. All six [M0 tasks passed acceptance](06-deliver/m0-signoff.md) on 16 December 2026. M1 kickoff is authorized. See the [implementation plan](04-develop/m1-implementation-plan.md). The project began on 4 December 2026. The [delivery plan](02-plan/README.md) targets 1 January 2027, subject to capacity review.

| Stage | Target | Status | Evidence to advance |
| --- | --- | --- | --- |
| [01 Requirements gathering](01-requirements-gathering/README.md) | Week 1 | Complete on 13 December | Frozen BRD v0.6, feature specs, acceptance cases, and open decisions carried into planning |
| [02 Plan](02-plan/README.md) | Started 13 December | Milestone sequence agreed. Capacity review remains open. | Prioritized backlog, effort and capacity check, owners, dependencies, and release target |
| [03 Design](03-design/README.md) | Week 2 | Baseline frozen | Reviewed workflows, data and calculation rules, privacy design, and testable acceptance cases |
| [04 Develop](04-develop/README.md) | After the M0 kickoff | M0 accepted on `phase-0-foundation` | The [M1 branch](04-develop/m1-implementation-plan.md) includes the signed-off M0 baseline. Track each story through its acceptance tests |
| [05 Test](05-test/README.md) | Weeks 3–4 | M0 local checks and CI passed. Product tests pending. | Acceptance and regression results, defect disposition, and release recommendation |
| [06 Deliver](06-deliver/README.md) | End of week 4 | Upcoming | Release decision, deployment verification, rollback readiness, and handoff |

Treat the dates as timeboxes. During planning, compare the proposed first release against capacity. If it exceeds the month, obtain agreement on which items to defer and reflect that decision in the BRD and backlog. Keep privacy and financial correctness in the release criteria.

Use each stage folder for its artifacts and link work back to the relevant BRD IDs. Record stage completion, model attribution, checks and blockers in the [Codex Evidence Pack](CODEX-EVIDENCE-PACK.md). Stage folders contain outlines until their work is authorized and completed.
