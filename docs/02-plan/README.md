# Plan

**Status:** Upcoming.

Record the approved scope baseline, prioritized backlog, estimates, available capacity, owners, dependencies, milestones and risks here. Map backlog items to BRD IDs and identify the first-release scope that fits within the one-month timebox.

Advance once the delivery scope, owners and milestones are agreed and deferred work is recorded.

## Branch milestones and completion tracker

| Milestone | Branch | Window | Feature scope |
| --- | --- | --- | --- |
| M1 Foundation and family planning | `phase-1-foundation` | 4–20 December 2026 | BR-01 through BR-04 and BR-08 through BR-12 |
| M2 Imports, simulations and assistant | `phase-2-intelligence` | 21–30 December 2026 | BR-05 through BR-07 and BR-13 through BR-15 |

Reserve 31 December for final regression and release readiness, with delivery targeted for 1 January 2027. M2 covers capabilities the BRD places after the proposed first release, including the Documents page and personal news. Delivering them within this window is a planning target subject to approved scope and capacity. See the [BRD milestone scope](../01-requirements-gathering/BRD.md#implementation-candidates-by-milestone) for the requirements to review. Requirements gathering remains active. Implementation requires explicit approval.

The [completion tracker](completion-tracker.csv) has one row per user story. Feature IDs group the subtasks, and each story has a test ID, test level, steps, expected result, deadline and status. Record the automation selector and completion evidence on the same row. A feature is complete when all its stories are complete and the required checks pass.

Start feature work from the applicable milestone branch after approval. Integrate M1 into M2 before work that depends on the foundation. Use small feature commits, validate before publishing, and integrate via a pull request with a passing Feature validation check. Keep `main` as the release branch.

## Progress as of 13 December 2026

**Active stage:** Requirements gathering. Scope sign-off is pending. The tracker has 63 planned stories and acceptance cases. Application implementation and executable product tests have zero completed stories.

| Milestone | Features | Planned stories | Progress |
| --- | --- | --- | --- |
| M1 Foundation and family planning | 9 | 42 | Requirements cover the offline POC, local accounts and family access, inventory, dashboards, forecasts and effective-dated calculations. Fourteen story target dates have passed while scope approval is pending. |
| M2 Imports, simulations and assistant | 6 | 21 | Requirements cover linked document uploads and extraction, advisor chat, RAG, configurable models, simulations, news and optional market quotes. Provider access and M2 capacity remain open. |

- **Published baseline:** GitHub commit `e70f460` contains BRD v0.4 with 12 features and 52 cases. GitHub Actions passed for that commit.
- **Current draft:** BRD v0.5 and the [CSV tracker](completion-tracker.csv) restore the later requirements from the project conversation. Local validation covers 15 features and 63 cases. The draft is pending review.
- **Schedule:** The 20 and 30 December milestone dates and 1 January delivery target remain in the tracker. The delivery target is at risk because requirements are still open and 14 M1 story dates have passed. Re-estimate scope and capacity at planning sign-off.
- **Validation gate:** The local hook and GitHub workflow were added earlier. The GitHub server-side required merge check remains unenforced because the ruleset request was denied.
