# Verified document imports

**BR-05 · Later release · Frozen planning baseline v0.6**

[Feature index](README.md) · [Business requirements](../BRD.md#business-requirements)

## Reviewed document workflows

**M2 addendum · 23 December 2026.** Use [owner review](documents-page.md) and [workflow stories](../../02-plan/m2-user-stories.md#document-workflow-stories) for the current pilot. The original loan pilot below remains the baseline.

| Source | Required review | Confirmed downstream effect |
| --- | --- | --- |
| Statement | Source line, page, missing or repeated values, amount and observation date | Dated balance for BR-01. Subsequent loan adjustments use Loans. |
| Structured eCAS | Check equity and bond matches by ISIN, units and total value. Review exact-name links and reject conflicts. | Atomic holding snapshots and valuations refresh BR-02. Live prices remain BR-15. |
| Payslip | Check pay date, net salary, deductions and separate employer benefits against gross where supplied. | Post or settle one receipt and link EPF, NPS and insurance components. Withholdings create no further cash outflows. |
| Insurance policy | Confirm reference, inception, coverage months, sum insured, payment months, premium, frequency and first unpaid due date. | BR-04 and BR-08 receive monthly, quarterly or annual bills. Limit changes to untouched future document premiums from the revised due date. |
| Invoice or receipt | Choose paid Shopping bill or EMI purchase. Verify date, price, deposit, annual rate, term and first EMI as applicable. | BR-01 and BR-04 record one paid bill or a deposit and loan instalments. BR-08 uses those events once. |
| Warranty | Confirm expiry on the receipt or a linked warranty card. | Calendar lists expiries. Individual Home alerts from 30 days before through seven days after expiry. No financial event. |
| Card statement | Confirm issuer, product type, network and optional outstanding balance. Check linked issuer terms independently. | Save the balance when supplied. Compare verified offers by category, validity, minimum spend, EMI eligibility, cap, fees and cash value of points. A comparison creates no purchase. |

Keep files, plan history and offers owner-only under BR-10. Existing grants may expose changes to permitted financial totals. Search is optional and independent of BR-14 model consent. Only the confirmed public card description may enter the search query. Issuer terms and remaining caps require manual verification. See [test boundaries](../../05-test/TDD.md#document-workflow-checks).

## Business outcome

Reduce manual entry while retaining user verification and traceability.

## Requirements

Start extraction after a supported file is uploaded and linked. Show progress, candidate fields and source pages. Keep extracted fields unconfirmed until accepted, even if the document is already available for cited questions.

- Use the [Documents page](documents-page.md) to upload and manage instrument-linked documents. Confirm the target instrument before applying extracted fields.

- Propose loan statements as the first pilot. Before confirmation, show whether each candidate will create a record or update an existing one, and identify any effects on scheduled payments.
- Accept supported statement uploads and extract candidate amounts, dates, rates, references and product types where present.
- Show extracted values with source evidence and an indication of missing or uncertain fields. Allow correction, rejection or confirmation before writing financial records.
- Identify identical uploads and potential record matches. Ask the user to resolve ambiguous matches before posting.
- Protect original documents and extraction results with owner access and the published retention rules. Sharing a financial record does not by itself grant access to the source document.

## Acceptance criteria

- Confirming an updated statement for an existing loan changes the balance on that record. Re-uploading the same statement creates neither a second loan nor duplicate EMI occurrences.
- A supported loan statement yields reviewable principal, rate, EMI, tenure and outstanding balance where available. The register changes only after confirmation.
- Re-uploading the same statement produces no duplicate loan or scheduled EMI. An unreadable balance remains unconfirmed.

## Feature relationships

**Depends on** [BR-01 Financial inventory](01-financial-inventory.md), [BR-10 Item privacy and sharing](10-item-privacy.md), [BR-12 Account and data controls](12-account-data-controls.md).

## Open decisions

Confirm hosted retention, additional provider layouts and production evidence requirements. The local file limits and supported types are documented on the Documents page.
