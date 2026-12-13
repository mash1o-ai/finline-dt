# Verified document imports

**BR-05 · Later release · Frozen planning baseline v0.6**

[Feature index](README.md) · [Business requirements](../BRD.md#business-requirements)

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

Confirm eligible file formats, initial statement types, document retention and evidence required for a confirmed match.
