# M2 Swagger review guide

**Design draft · 22 December 2026.** [OpenAPI 3.0.3 YAML](../03-design/m2-openapi.yaml) describes 28 proposed operations on 24 paths. Use a local Swagger viewer in read-only mode with external validation disabled. The placeholder server uses the reserved `.invalid` domain. The 70 [M1 operations](m1-api.md) and six document operations are served locally at `/api/docs` with JSON at `/api/openapi.json`.

## Local BR-05 pilot

Use synthetic files only. After the locked dependency install and migration, open **My money → select a loan → View or attach documents**. You can also use **Documents** and select an existing record. Try this UTF-8 text file or a searchable PDF with the same labels.

```text
Statement date: 2026-12-10
Balance: 50,000
EMI: 2,500
Interest rate: 8.25%
Tenure: 24 months
```

Check the quoted lines and page numbers. Correct the balance to ₹49,500 and confirm the date. Only the dated valuation changes. A newer valuation remains current. Check Home, Reports and My money. Use **Review EMI schedule** to enter changed terms, compare and approve them separately. A balance alone cannot change payment dates or amounts. Open tabs on the same browser receive a refresh signal without financial data.

| Live method and path under /api/v1 | Contract |
| --- | --- |
| GET /documents | Owner list includes status, extracted lines, link history and current balance. |
| POST /documents | Multipart file, kind and instrument_id. Synchronous local extraction accepts .txt and .pdf up to 2,000,000 bytes and 30 pages. Identical bytes on the same instrument return the saved document. |
| GET /documents/{document_id}/content | Owner-only binary attachment. |
| POST /documents/{document_id}/decision | Send target_revision and action reject or confirm. Confirmation requires amount_paise and observed_on. Identical retries apply once. Refresh on 409. |
| PUT /documents/{document_id}/link | Send target_revision and instrument_id. A move records the previous link and reopens review. Existing valuations stay on their prior instrument. |
| DELETE /documents/{document_id} | Remove the private file, extracted fields and link history. Confirmed valuations remain. |

All writes require the M1 session, matching origin and CSRF header. The live contract combines review and status in the list response and uses a composite revision plus content and decision matching for retries. The design YAML remains a proposal. Scans, OCR, encrypted PDFs, automatic schedule changes, indexing and Q&A are outside this pilot. Separate consolidated files by instrument before upload. Original bytes and extracted data share the local database and its backups. Review backup restore, attachment retention, load and hosted storage safeguards before using real documents.

## Contract review

All draft paths are relative to `/api/v1`. Each operation's `x-story-ids` links to the [test matrix](../05-test/TDD.md#m2-story-acceptance-matrix). The [LLD](../03-design/foundation-lld.md#m2-module-design) defines state transitions and data ownership.

| Capability | Review sequence | Negative case |
| --- | --- | --- |
| Documents | Upload one instrument-linked file, read status and candidates, then submit a decision with document and target revisions. | Reject missing link, stale revision and silent replacement. Deny title, bytes and evidence to a family member without file access. |
| Scenario | Compare dated overrides against an authorized revision. Return common-axis series, assumptions and gaps. | Missing contract details make the comparison incomplete. Never update the ledger. |
| Profile and consent | Test a profile with synthetic data, activate it and bind consent to the selected resources. | Denial or revocation prevents transmission. Never accept raw credentials in a question. |
| Retrieval | Ask against one readable file. Resolve citation IDs and page references under current permissions. | Reject scope expansion through additional IDs. Withhold unreadable pages and revoked excerpts. |
| Pricing and news | Confirm the instrument listing, refresh and read a quote, then query personal news. | Reject ambiguous exchange matches. Never expose holdings or loan details to feeds. |
| Advisor | Resolve the same scope and revision as the dashboard. Explain deterministic results and cite relevant evidence. | Withhold comparison rankings if a material fee is unknown. |
| Ticket | Create, reply, read notifications, resolve via operator action and request reopening. | Separate requester and operator response schemas. A family admin has no implicit ticket permissions. |

### Example proposed comparison

For `POST /api/v1/scenarios/compare`, use a synthetic snapshot with ₹5,000 available immediately before the first expense. This example illustrates the proposal only.

```json
{
  "scope": {"view": "individual", "revision": "snapshot-a"},
  "as_of": "2026-12-22",
  "horizon_days": 90,
  "kind": "recurring_expense",
  "starts_on": "2027-02-05",
  "ends_on": "2027-03-20",
  "frequency": "monthly",
  "amount_paise": 600000
}
```

The first affected point on 5 February has baseline 500000, scenario −100000 and delta −600000 paise. A 30-day run excludes this event. Retain original records in both runs.

### Promotion checklist

- Reuse the M1 cookie, origin and request ID policies. Require CSRF on non-GET operations. Bind durable POST retries to the actor, key and request digest. Recheck permissions before replay. Return 409 for stale revisions and 422 for invalid combinations.
- Enforce conditional fields in the backend. Family scope requires a family ID, an interruption needs a selected income source, a recurring charge needs a positive amount and frequency, and document relinking needs explicit acknowledgment. Clients cannot supply ownership or operator privileges.
- Run `uvx --from openapi-spec-validator==0.9.0 openapi-spec-validator docs/03-design/m2-openapi.yaml` from the repository root. First use may need package access. Inspect the draft locally with network access disabled in the viewer.
- At implementation, add only completed routes to FastAPI. Compare method, path, request, status and actual response with the reviewed operation. Extend the [contract audit](../../scripts/check_m1_api.py) with positive and denied calls before merging. The draft alone does not satisfy a tracker case.

**Review result.** The specification validated with openapi-spec-validator 0.9.0. The bundled Swagger UI 4.15.5 rendered 28 operations in Chromium with network requests blocked and execution disabled. Checked unique operation IDs, all 24 story links, request header requirements and method/path collisions with M1. The live audit covers implemented operations only. Provider integrations remain planned.
