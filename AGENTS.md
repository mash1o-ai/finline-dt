# FinLife BRD

This workspace supports the business requirements for FinLife, an India-first personal finance platform. The current working draft is the [FinLife Business Requirements Draft](https://chatgpt.com/space/page_f87b8f553afc8191b31d6b36fd0b6804).

## Product direction

- The proposed first release is a read-only web experience for one person using INR. It covers manual tracking, net worth, upcoming commitments, and allocation of income to obligations.
- Later phases introduce document extraction with user verification and a financial digital twin for scenario planning. Use deterministic calculations for financial results. AI can help extract records and explain results.
- Treat pricing, release dates, technology choices, and regulated integrations as proposals until confirmed.

## Working on requirements

- Use the [SDLC roadmap](docs/README.md) to find the active stage and keep artifacts in their stage folders. Preserve the frozen baseline and record proposed changes in the planning decisions. Implementation requires explicit user approval.
- Keep story status, test evidence and milestone branches in sync with the [completion tracker](docs/02-plan/completion-tracker.csv). Enable the local hook and run [feature validation](docs/05-test/README.md#automated-validation-gate) before publishing commits.

- Use the current BRD before revising scope or adding requirements. Preserve existing requirement IDs and record open decisions where they affect scope or acceptance.
- Write observable acceptance criteria with concrete examples. For financial calculations, specify the inputs, timing, expected results, and handling of missing data.
- Use illustrative data in examples. Distinguish confirmed records, estimates, and scenario assumptions.

## Codex Evidence Pack

- Use the [Codex Evidence Pack](docs/CODEX-EVIDENCE-PACK.md) to record each stage you perform on this project, including planning, requirements, implementation, review, validation, and delivery when applicable. Update it as stages finish and record any incomplete checks or blockers before handoff.
- Include the Evidence Pack update with each substantive change. Before handoff, verify that the entry links to the affected artifacts and names the checks actually run. When changes are published, record the commit or PR and CI result when available. Identify work that is still local or pending verification.
- Commit each reviewed, coherent change with its Evidence Pack entry on the branch appropriate to the active stage or milestone. Run the local validation gate before committing. At each stage handoff, record approval or outstanding decisions and link the relevant artifacts and verification. Commit the handoff before advancing.
- By default, push validated task commits to the matching GitHub milestone branch before handoff and verify the remote commit ID. Respect any request to keep work local. Never force-push.
- Note each contributing agent’s stage and the exact model identifier shown by the runtime or recorded in the run metadata. If the model cannot be verified, record `Not exposed`. Record model changes and delegated work as separate entries. For tool-only checks, identify the tool and record `N/A (tool only)` when no model performed the stage.
- Link the affected requirement IDs and the evidence someone can verify, such as file paths, test results, commits, or PRs. Keep credentials, personal financial data, and raw private transcripts out of the pack.
