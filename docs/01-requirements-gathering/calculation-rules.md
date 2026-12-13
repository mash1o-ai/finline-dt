# Effective dated calculation rules

**Status:** Included in the frozen requirements baseline v0.6.

The baseline digital twin uses deterministic rules. Each catalog entry identifies the product, jurisdiction, version, effective dates, rate mode, formula and source. A declared rate also requires a source URL and review date. Curators must substantiate these fields against the official publication before adding a government rule.

Effective windows include the start date and exclude the end date. Use an exact date for calendar years, Indian financial years and notification terms. For a fixed-at-opening product, select the applicable rule on the account opening date and retain it for accruals. For a periodic product, split accrual at each effective boundary. The catalog rejects overlapping versions, and calculations fail if an applicable interval is missing. This prevents a stale rate from silently filling a gap.

## Changing a calculation

1. Identify the official publication, its effective date, eligible products or cohorts, and transitional provisions. Record any corrections to prior publications separately.
2. For a rate-only change, append a new version and close the preceding interval at the new version's start. Keep prior entries and the catalog commit used for published reports. Record the source URL and review date.
3. For an arithmetic change, implement a new formula identifier while keeping the prior formula available for replay. Verify cases before, on, and after the effective date, plus any grandfathered accounts.
4. Retain the catalog revision, calculation inputs, and result provenance so a past report can be reproduced. Expose the applied rule, version and rate for each segment.

## Loan rate resets

- Record the policy or benchmark source, publication and effective dates, version, eligible lender and product, affected loan cohort, transition terms, and whether the change is prospective or expressly retrospective. Store the lender notice and contract inputs separately, with their own dates and source.
- Resolve fixed, floating and hybrid terms. Keep fixed-rate periods at their contractual rate unless a verified amendment applies. For floating and variable periods, apply the eligible benchmark plus spread and applicable caps or floors on the first eligible contractual reset date. A policy announcement, its effective date and the borrower’s reset date can differ. Split accrual at the actual reset date if the contract requires it.
- Use the applicable versioned calculation for day count, rounding and amortization. Follow verified terms or lender instructions to change the EMI, extend or shorten tenure, or apply both. Preserve paid instalments and retain previously generated schedules for audit. A verified retrospective correction should be traceable as an adjustment.
- When a lender confirms a revised schedule, use it for confirmed future dues. Show any modelled difference as a discrepancy for review. If the applicable rule, eligibility, reset date, balance, or repayment treatment is missing, keep the last confirmed lender schedule visible, flag it as potentially affected, and avoid presenting a revised amount as confirmed.

## Proposed first calculation

Validate the requirements with simple interest on constant principal, a user-supplied decimal annual rate, actual days divided by 365, and rounding once to the nearest paise. This is an illustrative calculation. Confirm which products, compounding schedules, legal rules and withholding calculations are needed for the first release and identify the approver for each rule.

Use illustrative term transitions and fixed-at-opening rates in acceptance cases. Finalize the BRD and feature requirements and obtain explicit implementation approval before building the engine or adding government rules.
