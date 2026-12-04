# Verified document imports

**BR-05 · Later release · Draft for approval**

[Feature index](README.md) · [Business requirements](../BRD.md#business-requirements)

## Business outcome

Reduce manual entry while retaining user verification and traceability.

## Requirements

- Accept supported statement uploads and extract candidate amounts, dates, rates, references and product types where present.
- Show extracted values with source evidence and an indication of missing or uncertain fields. Allow correction, rejection or confirmation before writing financial records.
- Identify identical uploads and potential record matches. Ask the user to resolve ambiguous matches before posting.
- Protect original documents and extraction results with owner access and the published retention rules. Sharing a financial record does not by itself grant access to the source document.

## Acceptance criteria

- A supported loan statement yields reviewable principal, rate, EMI, tenure and outstanding balance where available. The register changes only after confirmation.
- Re-uploading the same statement produces no duplicate loan or scheduled EMI. An unreadable balance remains unconfirmed.

## Feature relationships

**Depends on** [BR-01 Financial inventory](01-financial-inventory.md), [BR-10 Item privacy and sharing](10-item-privacy.md), [BR-12 Account and data controls](12-account-data-controls.md).

## Open decisions

Confirm eligible file formats, initial statement types, document retention and evidence required for a confirmed match.
