# M2 Swagger review guide

**M3 branch update.** [Processing mode and mandatory disclosure preview](m3-p0.md#api-and-storage) supersede the one-step hosted requests below.

**Design draft · 22 December 2026.** [OpenAPI 3.0.3 YAML](../03-design/m2-openapi.yaml) describes 28 proposed operations on 24 paths. Use a local Swagger viewer in read-only mode with external validation disabled. The placeholder server uses the reserved `.invalid` domain. The 70 [M1 operations](m1-api.md) plus nineteen document, two scenario, five profile, four pricing, seven assistant, two asset grouping, five support and four personal ledger operations are served locally at `/api/docs` with JSON at `/api/openapi.json`.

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

All writes require the M1 session, matching origin and CSRF header. The live contract combines review and status in the list response and uses a composite revision plus content and decision matching for retries. The design YAML remains a proposal. Scans, OCR, encrypted PDFs and automatic schedule changes are outside this pilot. See offline document questions below for indexing. Separate consolidated files by instrument before upload. Original bytes and extracted data share the local database and its backups. Review backup restore, attachment retention, load and hosted storage safeguards before using real documents.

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

## Personal What-if comparison

Open **Forecast → What if? Compare six months**. The simulator uses today's UTC date through the day before the six-month anniversary. The underlying 30/90-day forecast window stays independent. Compare known inputs, inspect dated cash differences, then clear the scenario. No simulation or override is stored. The chart uses end-of-day balances. Minimum cash and the first shortfall also consider opening cash. Missing opening cash leaves absolute amounts unknown. The change itself can still be calculated.

1. GET `/api/v1/scenarios/inputs` for the signed-in individual's revision, date range and eligible sources. A recurring source combines already generated and future occurrences. One-off receipts are separate choices.
2. POST `/api/v1/scenarios/compare` with the session CSRF header. Replace the example dates with dates in the returned window and copy its revision.

```json
{
  "revision": "<revision from inputs>",
  "kind": "recurring_expense",
  "starts_on": "2027-02-05",
  "ends_on": "2027-03-20",
  "amount_paise": 600000
}
```

With ₹5,000 available before this charge, the 5 February balance falls to −₹1,000. The monthly charge repeats on 5 March. Month-end charges follow the existing calendar rules. For `income_interruption`, replace amount_paise with source_id. Only remaining earned or passive income on the selected stream within the inclusive range is removed. Actual receipts and other streams stay in the baseline.

A stale revision returns 409. Invalid date windows, empty interruptions and incompatible fields return 422. The live endpoints infer owner, as-of date, horizon and monthly frequency on the server. The YAML describes broader future options. Family simulations, early repayment, retirement and long-term growth remain outside this slice.

### Promotion checklist

- Reuse the M1 cookie, origin and request ID policies. Require CSRF on non-GET operations. Bind durable POST retries to the actor, key and request digest. Recheck permissions before replay. Return 409 for stale revisions and 422 for invalid combinations.
- Enforce conditional fields in the backend. Family scope requires a family ID, an interruption needs a selected income source, a recurring charge needs a positive amount and frequency, and document relinking needs explicit acknowledgment. Clients cannot supply ownership or operator privileges.
- Run `uvx --from openapi-spec-validator==0.9.0 openapi-spec-validator docs/03-design/m2-openapi.yaml` from the repository root. First use may need package access. Inspect the draft locally with network access disabled in the viewer.
- At implementation, add only completed routes to FastAPI. Compare method, path, request, status and actual response with the reviewed operation. Extend the [contract audit](../../scripts/check_m1_api.py) with positive and denied calls before merging. The draft alone does not satisfy a tracker case.

**Review result.** The specification validated with openapi-spec-validator 0.9.0. The bundled Swagger UI 4.15.5 rendered 28 operations in Chromium with network requests blocked and execution disabled. Checked unique operation IDs, all 24 story links, request header requirements and method/path collisions with M1. The live audit covers implemented operations only. Provider integrations remain planned.

## Consolidated holdings pilot · US-05-02

Open **Documents → Import multiple investments** and choose the [synthetic holdings CSV](holdings-example.csv). Enter the statement date and preview. In an empty account the four positions total ₹3,025. Confirm once and reopen Home. Repeat the import to verify that no additional value appears.

### Full NSDL statement

For a searchable NSDL CAS with the supported portfolio composition layout, upload the original PDF and leave **Holdings as of** empty. The importer uses the printed statement date and rejects a conflicting entered date. It reads equity, corporate bond, demat mutual fund and mutual fund folio tables, groups positions by ISIN and checks the category and statement totals. Pledge details and transaction history are excluded. Zero-unit, zero-value rows are omitted. Review abbreviated names and ISINs, especially where the same issuer has several instruments. The displayed page is the first contribution to the combined holding. Totals that do not reconcile block import. Other layouts, scans and password-protected files may require a converted table.

For a file already in **Documents → Saved files**, select it and choose **Read holdings from this file**. This sends `document_id` instead of `file` to the portfolio endpoint and keeps the original link. No new attachment is created. For a newly attached statement, the portfolio composition heading signals an eCAS instead of a single balance.

### Structured holdings table

Use a single consolidated position per ISIN, with total market value in INR. Include holdings across all accounts in that total. The importer accepts up to 500 rows in CSV, UTF-8 text or selectable PDF tables within the document limits. Simple rows use ISIN, name, type, units and value in that order. Delimited headers can also identify fields in a different order. Examples of supported headings include Quantity and Market Value (INR). Quote CSV amounts containing commas. A structured eCAS may also have Equity Shares and Bonds and Debentures sections with separate ISIN, Security Name, Qty and Market Value headers. Convert other provider-specific layouts first. Scans, encrypted files, transaction ledgers and arbitrary statement layouts are unsupported. The type must identify stock/equity, bond/debenture, ETF, mutual fund, REIT or InvIT. ISIN format is checked locally without registry verification.

POST multipart data to `/api/v1/documents/portfolio` with file and observed_on. After reviewing all matches, repeat with approval set to the returned revision. Preview is transient. Confirmation saves one private original under the first holding, searchable by filename under eCAS. Revision 0011 stores dated units, ISIN and valuation per instrument. Each new investment starts private. Existing grants continue to apply to updated values. Match by ISIN first. Verify proposed exact name and type links to previously unlinked investments. Cancel if a suggested creation would duplicate a differently named manual record. Use a later statement date to update a previously imported holding.

Invalid rows and repeated ISINs reject a structured table. Ambiguous matches, changed same-day snapshots and stale actionable previews block confirmation. Older rows and unchanged snapshots are skipped. Absent previously imported holdings stay in inventory. No sales, cash movements, taxable gains or transaction histories are inferred.

## Optional hosted Document AI · BR-14 and BR-05

In **Account and data → AI models and privacy**, select OpenAI or Claude, enter a supported model ID and the provider API key, then choose **Save to my account** or **Use in this tab**. Saved credentials are encrypted on the server and available after sign-in. Tab-only credentials clear on sign-out or refresh. Either configuration can be removed in the same panel. Never use shared devices, example keys from logs or real credentials in Swagger. Use trusted HTTPS between browser and backend. Keep request bodies out of proxy logs. The hosted provider may charge and retain submitted data under its own terms.

In **Documents**, select one saved file and choose **Extract items or ask AI**. Each share action permits one call. It sends the indexed text of that entire file, including personal identifiers, and the optional question through the backend. Decline by closing the window. No household data or other files are added. Offline search and CAS import remain available without keys.

* `POST /api/v1/documents/{document_id}/ai-preview` takes `provider` (openai or claude), `model`, `api_key`, `revision` (the file index revision), `allow_once` (true) and an optional `question`. The backend verifies ownership, CSRF and index freshness. Omit `api_key` to use the signed-in account’s saved credentials. It rejects incomplete indexes or more than 100,000 indexed characters. Fixed HTTPS destinations are OpenAI Chat Completions with JSON mode and Anthropic Messages. Redirects and arbitrary base URLs are unsupported.
* An empty question requests draft items. A question returns text and page excerpts. Excerpts must occur in the cited page. Review all inferences against the original. A matching quotation cannot guarantee the answer or financial classification is correct. Invalid provider output and provider failures return a generic error without exposing the response.
* **Create private item** sends the reviewed name, category and kind to `POST /api/v1/instruments` with `source_document` and an optional initial valuation. It creates no payments or recurring schedules. Normalized label matches, repeated suggestions and same-source retries are blocked. Different names for the same product still require manual review. Use the specialized portfolio importer for securities and payslip review for payroll postings.

Automated checks use synthetic text and mocked provider responses. Live billing and model-specific behavior require separate provider testing.

## Saved configuration and chat document retrieval

Generate a stable Fernet key using the backend environment.

```sh
backend/.venv/bin/python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'
```

Set the output as `FINLIFE_AI_ENCRYPTION_KEY` in the backend environment or private Docker Compose env file. Keep the key separate from database backups and source control. Use the same key across restarts and backend instances. Losing it requires clearing and re-entering the saved provider credentials.

1. Save a model under **Account and data → AI models and privacy**.
2. Upload readable documents into **Documents**. Migration 0020 backfills existing indexed pages. For older files without an index, open the file and build its index first. Image-only scans and encrypted files require readable text before they can participate.
3. Open **Chat** and optionally select **Include my current finances**, **Search my documents**, or both. Leave the record selector empty to search all your documents or select a financial record to narrow the search to its attachments.
4. Ask a question and choose **Share once and ask AI**. FinLife ranks passages locally with sparse term vectors and sends up to six excerpts, the question and any selected record summary. Answers show the cited file, page and excerpt. **Send locally** still runs the existing ledger workflow.

`GET /api/v1/hosted-model` returns provider and model metadata for the signed-in user. `PUT` stores encrypted credentials and `DELETE` removes them. Mutations require CSRF protection. The chat preview uses `search_documents` to request retrieval and returns `sources`. Set `include_finances` to true to include the signed-in account’s current net worth, month-to-date cash flow, recent activity, a 30-day projection and matching records. Each option requires approval for the request. The server rebuilds the personal snapshot from the ledger and excludes family accounts, private notes and credentials from the prompt. A selected record narrows document retrieval. The finance summary remains personal and account-wide. The provider receives neither the vector index nor access to the document repository. Sparse retrieval matches terminology and can miss paraphrases.

## Offline model profiles

Open **Account and data → AI models and privacy**. Add Brief, test it with sample data, then activate it. Choose one scope and select **Allow once and summarize**. Compare the same snapshot with Detailed. Both use built-in deterministic templates. These offline profiles never fall back to a network provider. Optional Document AI is configured separately in the same window. Hosted demo verifies that the local policy blocks processing even when a client attempts to allow it.

The live contract is a restricted subset of the design proposal. Paths below are relative to `/api/v1/model-profiles`. The server chooses the runtime. Profile definitions are immutable, and removing and recreating a profile assigns a new ID. All operations require a signed-in owner. Writes require the existing origin and CSRF checks.

| Method | Purpose |
| --- | --- |
| GET collection | List the current user's profiles, status and last decision. |
| POST collection | Add one of `brief`, `detailed` or `hosted-demo` in the model field. Duplicate adds return the existing profile. |
| POST /{profile_id}/actions | Set action to test, activate or disable. Activation requires a test and clears previous decisions. Disabled profiles need a fresh test. |
| POST /{profile_id}/consents | Set decision to allow_once with scope and optional resource_id. The same request returns a summary. Decline and revoke take no resource ID. |
| DELETE /{profile_id} | Remove profile and cascade its last decision. |

The personal forecast scope (`forecast`) uses opening and closing cash and warning count for 90 days. For `family`, select a current family ID to compare eligible pledges and projected shared bill gaps. Exclude names, member IDs, notes, accounts and private funding links. For `record`, select an owned active instrument to obtain its latest dated value. For `document`, select an owned file to count extracted fields. No document excerpts are used.

A single database transaction checks active profile and resource access before producing a local summary. Only the most recent decision metadata is kept, including scope, resource ID and time. No reusable permission, generated text or prompt is stored. Repeat analysis requires another explicit request. Changing profiles, disabling or deleting removes the corresponding decision. Revoke clears the displayed summary and replaces the decision with a revocation. Hosted Document AI has its own per-request consent and never uses offline profile permissions.

## Offline document questions

Use synthetic files. Activate Brief or Detailed in **Account and data → AI models and privacy**. Open a linked document, choose **Index this file** if prompted, and enter a question such as “What is my EMI and early closure fee?” Select **Allow once and ask**. Click a numbered source to recheck access and read the cited passage. **Clear answer** removes the question and result from the view. To correct a balance use the separate review form.

New uploads build a private page index in the same transaction as the file. Migration 0013 preserves older originals without parsing them during migration. Rebuilding replaces the index and invalidates old references. Relinking removes the index until reprocessed. Deleting the file cascades to its passages. The local database and backups contain readable text. The application does not persist questions or answers.

| Operation under /api/v1/documents/{document_id} | Behavior |
| --- | --- |
| POST /index | Reprocess the saved original. Return updated index_revision and unreadable_pages. |
| POST /questions | Send question, active profile_id, revision equal to index_revision, and allow_once set to true. Returns a summary, model, document name, page citations, missing topics, differences and incomplete page numbers. |
| GET /citations/{citation_id} | Resolve a reference under the current owner, index and active profile. |

The two POSTs require session CSRF protection. Family grants never grant file access. The service checks authorization before retrieval and before returning results. Changing or disabling a profile, revoking permission or moving the file invalidates old references. A new question requires fresh permission. Hosted profiles are blocked.

This pilot uses local keyword retrieval and template summaries. It quotes matching lines for recognized topics, such as EMI, rates, balances and early closure fees. Other questions use a same-line keyword match. Up to four distinct excerpts per topic are shown. Different lines may represent different periods, so review them before acting. Missing evidence does not mean a fee is zero. Each page is limited to 100,000 characters and 500 sections of up to 400 characters. Empty, unreadable and truncated pages are flagged. Entirely unreadable or encrypted files remain unsupported. There is no OCR, external model, semantic search or multi-file analysis.

## Payslip review

Open **Documents → Import a salary slip** and upload the [synthetic payslip](payslip-example.txt). For a saved statement, open the file and select **Use this file as a payslip**. Review the pay date, source lines, amounts and target records. Correct values, clear unwanted rows and add missing components. Select a specific instrument when several match. Confirm only after receipt. The first flow saves the original against Salary for private Q&A. The second preserves the original document link. Deleting a file leaves approved financial history in place.

The example creates ₹80,000 of received income after ₹6,000 EPF, ₹2,000 NPS, ₹1,000 health insurance and ₹11,000 tax on ₹1,00,000 gross. Employer EPF of ₹6,000 is separate. Inspect **My money → Salary → Payslip history** or open an individual investment or insurance record. Deductions do not create another withdrawal. Employer contributions do not increase cash. Provide independent dated balances for EPF and NPS and actual policy terms for insurance. Neither full asset balances nor coverage can be inferred from contributions.

The local parser recognizes labelled INR amounts in text and searchable PDFs. It accepts one or more complete label–amount pairs per line. Check statements containing multiple periods, repeated labels, unrecognized benefits, separate YTD columns or unusual layouts manually. Upload one pay period at a time. If gross is present it must equal net plus employee deductions. A recurring income plan is never created automatically. Review pending salary events dated differently from actual payment before import.

POST multipart to `/api/v1/documents/payroll` with one file or document_id. The first request returns a digest and suggestions without saving. Resubmit with the same input and approval JSON, for example:

```json
{"paid_on":"2026-12-15","digest":"<preview digest>","amounts":{"Net pay":8000000,"Gross pay":10000000,"EPF":600000,"NPS":200000,"Health insurance":100000,"Income tax":1100000,"Employer EPF":600000},"targets":{"EPF":"<owned EPF instrument ID>"}}
```

Amounts are integer paise. Omitted targets create private instruments. One transaction links the receipt and components. Exact retries are safe. Changed approvals for the same file, partial receipts and conflicting same-date salary entries return 409. An exact existing salary event on the selected instrument is reused. GET the same route to read owner-only history. Payroll components reference the salary event and the receiving instrument. Account deletion cascades to these details.

## Document plans and card rewards

Migrate to 0015. Under Documents choose an existing record or create one, then select a document type. A new linked record starts empty. Use searchable PDFs or UTF-8 text with one labelled value per line and ISO dates. Review extracted values against the original. Repeated or missing labels require manual review. A file alone creates no cash flows. The owner can filter originals by record and type, search filenames and download or delete a file. Confirmed plan history, offers, reminders and cash flows survive file deletion. Account deletion removes private records. Protect the local database and backups, including any sensitive data in original statements.

| Type and linked record | Example inputs on separate lines | Effect after confirmation |
| --- | --- | --- |
| Policy · insurance | Policy start date 2027-01-31, Next premium due date 2027-01-31, Premium 1500, Frequency quarterly, Policy term 20 years, Payment term 10 years, Sum assured 500000 | 40 premiums totalling ₹60,000. Payment term runs from inception. The first unpaid date anchors monthly, quarterly or annual payments before the exclusive term end. Revisions replace untouched document bills from that date. Existing commitments, edits and settlements in that window block replacement. |
| Receipt · Shopping bill | Invoice date 2026-12-01, Invoice total 13000 | Record one paid expense on the purchase date. Use one record per purchase. |
| Receipt · EMI purchase | Same invoice plus Down payment 1000, Interest rate 0%, Tenure 12 months, First EMI due date 2027-01-31 | Record ₹1,000 paid and ₹12,000 principal with 12 instalments of ₹1,000. Verify the fixed-rate estimate including the last payment against lender terms. Use Loans for subsequent revisions. |
| Warranty · linked purchase or expiry on receipt | Purchase date 2026-12-01, Warranty expiry 2027-12-01 | No expense for the card. Calendar lists all expiries. Individual Home shows in-app reminders from 30 days before through seven days after expiry. Use one source for each warranty. No email or push. |
| Card statement · Credit card | Statement date 2026-12-01, Bank Example, Card type Gold, Network Visa, Total amount due 3000 | Record product details and optionally the outstanding balance. Review without adding a second purchase expense. Avoid full card numbers and sensitive identifiers. |

All amounts on the wire are paise except rates. The following operations are under `/api/v1/documents`.

- `POST /{document_id}/plan` previews terms. Repeat with `?confirm=true` and the same target revision to apply atomically. `GET /plans` returns private plan history. A replacement retains earlier snapshots.
- `POST /offers/search` requires a matching reviewed card, public name and one-time consent. Optional Brave Web Search uses `FINLIFE_BRAVE_SEARCH_KEY` in the backend environment. Leave it unset for offline operation. Provider terms and costs apply. Only the reviewed bank, product and network with a generic offer query go to Brave. The optional Google link opens a separate search. Both providers can observe the request and its originating IP. Never include personal details in product names. Check issuer links before saving rates. Search results cannot change records.
- `GET /offers` lists saved terms for active cards. `POST /offers` saves or replaces terms by card and offer name. Use a public issuer HTTPS link, inclusive validity dates, exact merchant or category (or All), minimum spend, remaining reward cap, fees and EMI eligibility. For cashback, per_100 is paise per ₹100 prorated to whole paise. For points it is whole points per complete ₹100 multiplied by the confirmed redemption value in paise.
- `POST /compare` ranks eligible positive savings across active cards for a proposed date, category, amount and EMI choice. Each offer stands alone. At ₹3,000, 5% cashback capped at ₹200 returns ₹150 before fees. Review available credit, interest, exclusions, reward redemption and remaining cap separately. The comparison records no expense and makes no payment. Update caps manually after spending.

## Stock and REIT pricing

Migrate to 0016. In **My money**, open an active Stock or REIT. Confirm the trading symbol, exchange and units from the broker. The latest eCAS units take precedence. Under **Enter a unit price**, enter a positive price and its local observation time. **Refresh local price** reads the optional operator feed. Both update the dated valuation, including any shared totals, without changing cost basis, transactions or units. A subsequent manual valuation or new holdings snapshot pauses pricing until reconfirmation. Archiving or changing instrument kind removes the binding.

For an offline test set the backend environment variable `FINLIFE_QUOTES_FILE` to an absolute, readable JSON file path. For Docker mount the file read-only and use the container path. Supply a fresh timestamp on each price change. The following example is synthetic and must be dated within the past 24 hours for testing.

```json
[{"symbol":"DEMO","exchange":"NSE","currency":"INR","unit_price":"360.00","observed_at":"2026-12-24T00:00:00Z"}]
```

The feed accepts up to 5,000 rows and 1 MB. Duplicate keys are ambiguous. Missing or malformed data preserves the previous quote. A newer valid observation must be no earlier than the current valuation date. Stale prices retain their original observation time. NSE and BSE use INR. NASDAQ and NYSE use USD, with native value shown and INR valuation unknown until a manual valuation is provided. No FX or Yahoo network calls occur.

| Method under /api/v1 | Contract |
| --- | --- |
| GET /instruments/{instrument_id}/quotes/latest | Owner-only revision, imported units, listing, quote source, age, freshness and offline state. |
| PUT /instruments/{instrument_id}/listing | Submit revision, symbol, exchange, currency, units as a decimal string, confirmed true and automatic preference. |
| POST /instruments/{instrument_id}/quotes | Supply Idempotency-Key and revision. Include unit_price as a string and timezone-aware observed_at together for manual entry. Otherwise read the local feed. |
| POST /quotes/refresh | Check opted-in active listings for the signed-in owner. Return count of changed states. The visible app polls on session start and every 15 minutes. No background worker runs when closed. |

## Slice 6 · Guided assistant

The local pilot uses guided questions and offline evidence templates. No new schema is needed after 0016. All three operations below are read-only under `/api/v1/assistant`.

- **Home → Ask about my forecast** uses `GET /explain?horizon_days=30` or 90. It shows starting cash, movements through the first gap and missing inputs. Same-name subscriptions are possible duplicates only. Recorded closure dates assume unchanged payments. Missing dates or balances prevent a final date estimate. The family view passes `family_id` and returns shared bills, eligible promises, received amounts and projected gaps only.
- **Documents → linked loan → Ask about this file → Can I prepay and keep my cash buffer?** requires an active Brief or Detailed profile. `POST /documents/{document_id}/compare` takes CSRF, profile_id, revision, allow_once, buffer_paise and prepay_paise. A single readable fixed INR prepayment fee and sufficient recorded outstanding balance are required. The 30-day minimum includes starting cash and forecast day-end balances. Subtract the immediate prepayment and fee once, with no assumed EMI reductions or interest savings. Check the original fee and lender terms. Incomplete forecast inputs, ambiguous evidence and percentage fees prevent ranking. No payments or schedule changes occur.
- **Individual Home → Investments or Liabilities → News** reads `GET /news?category=investment` or `liability`. Omitting category defaults to investments. Set the backend variable `FINLIFE_NEWS_FILE` to an absolute path to a permitted local JSON array up to 1 MB and 2,000 articles. Use short headlines and publisher names up to 80 characters. In Docker mount it read-only. No external requests occur until a user opens a publisher link. The newest 30 matching stories are shown. An absent feed differs from no matches.

Synthetic feed example for a confirmed NSE listing and floating or hybrid loan

```json
[
  {"headline":"Illustrative results","publisher":"Example","published":"2026-12-15","url":"https://example.org/results","symbol":"DEMO","exchange":"NSE"},
  {"headline":"Illustrative benchmark change","publisher":"Example","published":"2026-12-15","url":"https://example.org/rates","topic":"Floating rate"}
]
```

Exact ticker and exchange take precedence over topic. Other topics match instrument kind without regard to case. Duplicate URLs or headlines and future articles are excluded. Validate publisher licensing, attribution, freshness and refresh cadence before enabling external syndication. This pilot has no live news connector or general-purpose conversational model.

## Slice 7 · Help and Support

Migrate to 0017. In **Account and data → Help and Support → My Tickets**, open New ticket. Enter the category, subject and description. Omit passwords, account details, financial amounts, original files and logs. The optional preview shows a recent request ID, operation template and status. Selecting a different entry clears consent. The server rebuilds the three fields from the requester's recent activity in the current process. Expired or unavailable references can be omitted. Attachments, email and external ticket systems are disabled.

### Local operator setup

Use separate synthetic requester and operator accounts. The deployment owner should check the intended operator's immutable account ID using a local database console, for example `SELECT id FROM account WHERE username='operator-demo'`. Set `FINLIFE_SUPPORT_IDS` in the backend environment to the approved comma-separated account IDs without spaces. For PostgreSQL Compose, put it in the private env file and recreate the backend service. Restart all backend processes when changing access. No operators are enabled by default. Verify the operator sees **Support queue** and the requester does not. A family admin is never implicitly an operator.

1. Select an unassigned ticket using category and priority. **Assign to me** grants thread access. **Return to queue** releases the ticket. A different operator must claim it before reading it. The requester cannot claim their own ticket.
2. Reply or ask for information. Requesting information sets Waiting for user. A requester reply resumes In progress. Internal notes stay private and generate no requester notification. For suspected disclosure or corruption, flag an urgent incident with a safe public message, stop risky handling, and contact the deployment incident owner separately. No automated incident paging is configured.
3. Record the resolution. A requester can close the ticket or request reopening with a reason. It stays Resolved until operator review. Closed tickets are final in the local pilot. A requester sees an unread marker per updated ticket and can mark it read. Visible sessions check for support updates every minute and on focus. Refresh tickets to reload an open conversation.
4. If sign-in is unavailable, contact the local deployment owner through an independently verified channel. Provide a request reference only. Do not share a passphrase or request access through another family account. Hosted recovery, SLA, escalation ownership and retention require separate approval.

| Method under /api/v1/support | Contract |
| --- | --- |
| GET /tickets | Own threads plus authorized operator work. Unassigned queue entries expose triage metadata only. |
| POST /tickets | Category, subject, description and optional request_id with consent. Idempotency-Key is scoped to the requester. Conflicting reuse returns 409. |
| GET /tickets/{ticket_id} | Requester or assigned operator only. Internal events are filtered on the server. |
| POST /tickets/{ticket_id}/actions | Supply current revision, action and message where required. Stale public actions return 409. Public changes and history commit together. |
| GET /notifications | Unread references belonging to the signed-in requester. |

Use the local pilot with synthetic content. The queue currently loads eligible conversations together. Review pagination, polling, operational audit retention and rate limits before hosted deployment.

## Personal chat · BR-07 and BR-14

Open **Chat** while signed in. The last 20 turns stay in the current view. **Clear chat**, navigation, reload and sign-out discard the conversation. Changes already confirmed remain saved.

| Try locally | Result |
| --- | --- |
| Net worth, income, upcoming bills, overdue payments | Read the signed-in user's summary or calendar. The summary includes known balances only. |
| Forecast, duplicate subscriptions | Use the existing 30-day personal forecast explanation. |
| Select an instrument and ask for history | Read dated valuations of that instrument. |
| Set Home value to 75,00,000 | Preview a dated observation for the item named Home. |
| Rename Savings to Emergency savings | Preview a name change. |
| Set Repairs amount to 450 | Preview one unpaid occurrence. The recurring schedule stays unchanged. |

The record selector disambiguates similar names. **Correct a record** lists fields supported for that type. Items support name and private notes. Available financial fields include current valuation, cost basis, goal amount and date, maturity, credit limit, minimum payment and reset date. Events support name, unsettled expected amount, due date, certainty and applicable credit or expected interest. Review the old and proposed values and choose **Confirm correction** or **Cancel**.

The chat uses existing owner-scoped inventory and event APIs. PATCH requests carry the existing revision. A valuation POST sends the item revision in `expected_revision` and the prior date and amount in `expected`, or null for no valuation. The server checks both inside the write transaction before appending today's value. A concurrent change returns HTTP 409. Refresh and review again. Existing family grants can reflect a confirmed change. There is no chat action for a transfer, deletion, access change, historical settlement rewrite or direct alteration of another person's records. Use the dedicated screens for loan schedules, family planning and document review.

### Broader questions

Configure OpenAI or Claude in **Account and data → AI models and privacy**. **Share once and ask AI** calls `POST /api/v1/assistant/chat-preview` with the selected provider, model, API key, question, optional instrument_id and allow_once. Session, origin and CSRF checks apply. The server looks up one active, owned instrument when selected. The provider gets the question and optionally its label, type, category, balance in paise and observation date. No prior turns, private notes, files, event history or family plan are automatically included. Provider charges may apply. The reply is plain text with no mutation capability. Check answers against the underlying records. This is not a live market or web search.

## One asset with linked records · BR-01 and BR-02

Run the normal backend migration to revision 0019 before starting the updated application. In **My money → Add an item**, choose **Other assets → Property** or **Vehicle**, enter its current value and save. A property held for investment needs just one record. Use **Manage** on Home or select the record in My money.

| Action | Result |
| --- | --- |
| Add linked loan | Preview and approve a loan schedule. New loans and new private items accept an optional `asset_id`. Rate revisions keep the existing link. |
| Link existing record | Use `POST /api/v1/assets/{asset_id}/parts/{part_id}` for an owned liability, insurance policy, bill, income stream or goal. Add `?remove=true` to detach without cancelling any payments. |
| Plan insurance or upkeep | `POST /api/v1/assets/{asset_id}/expenses` creates a linked bill or policy and one event or repeating commitment atomically. Supply kind, label, amount_paise, starts_on, frequency and estimated. Use once, weekly, monthly or yearly. |
| View payment timeline | Review remaining payments and receipts. Open the linked record for edits, documents or valuations. Calendar handles settlements. Repeating payments materialize on a rolling 90-day horizon. |

The personal dashboard and inventory summary return `components` with the parent ID, child IDs, recorded debt and equity. A ₹50 lakh home with ₹10 lakh outstanding shows ₹40 lakh equity. A planned ₹15,000 painting job affects cash on its due date. It does not change today's valuation. Missing balances yield unknown equity. Update outstanding debt from the lender's statement. A payment alone does not establish the remaining principal.

Each child belongs to at most one active group. A second link returns 409. Unlink first to move it. Archiving detaches membership. Verify the remaining schedules separately. Migration copies existing direct bill, insurance and liability references to active assets or investments of the same owner. The separate Related item reference remains available for cash accounts. Group membership gives no access to other records and does not propagate family grants.

## Personal budget and impact reviews · BR-02, BR-07 and BR-14

The personal Home report separates recorded monthly flows from remaining scheduled costs. Choose a month to see income, outflows by activity and the balance left over. Debt payments and investment contributions are cash outflows. Transfers are excluded. Partial payments reduce the scheduled remainder.

* `POST /api/v1/assistant/subscriptions` creates a private bill and recurring schedule. Choose streaming, mobile, gadget, broadband or another subscription. Stopping tracking closes future unpaid entries after today. The provider contract and automatic payments remain in place.
* `POST /api/v1/assistant/india-news-preview` loads recent public finance headlines on demand from India editions of Google News, RBI and Economic Times Wealth. Use `?offers=true` for a public search for bundles and recharge plans. These queries contain no portfolio information. Feed availability varies. Enter a headline or verified price manually when needed. No background alerts or automatic sign-ups.
* `POST /api/v1/assistant/impact-preview` accepts a topic of audit, news, trip, emi or offer. Local previews make no financial writes. A trip is a single payment. An EMI repeats monthly for the specified term. The 90-day comparison uses scheduled flows and the starting cash estimate. Full commitment spans the entered term. Annual cost comparisons use 52 weekly, 12 monthly or one annual payment and a user-verified alternative cost for one year.
* News matching uses the supplied headline, recorded holdings and loan terms. A 25 basis point illustration holds principal constant for a year. It gives no prediction of actual lender action or tax owed. Check the original notice and effective date. This is not an automated legal or tax determination.
* Optional OpenAI or Claude sharing sends two requests using the configured model, one cash-flow review and one topic specialist. Only the selected headline, scenario and aggregate financial context are shared, including month-to-date activity totals for a budget review. Avoid personal details in entered headlines. Provider fees may apply. Local calculations remain available if a provider fails. AI has no payment, booking or data-editing tools in this workflow.

## Demo data and personal finance reset · BR-12

On an empty personal dashboard, select **Try demo data → Load demo data**. The same action is available from **Account and data**. Loading examples requires an empty ledger, including archived instruments and calculation rules. A separate empty account is the safest choice for exploring while keeping existing finances.

The examples are persistent, editable private records labelled “Demo”. They include four calendar months of activity through today, salary and rental income, rent paid, subscriptions, NPS, equity, savings, a deposit, insurance, a vehicle and a rental property with a floating mortgage. The standard loan engine creates a 120-month schedule. Painting and servicing appear as future estimates. No family membership, provider request or live market binding is created.

**Reset personal finances** clears real and sample personal finances together. Save needed files separately before resetting. The existing JSON export covers selected financial records and does not include uploaded files or provide a full restore. Review the counts, type RESET and enter your passphrase. Each reset stores a private recovery version for 30 days.

| Endpoint under /api/v1/me | Behavior |
|---|---|
| GET /finances | Returns owned instrument, document and rule counts, a snapshot for confirmation and unexpired recovery versions. |
| POST /finances/demo | Adds private samples in one transaction. Returns 204 or 409 if the ledger is populated. |
| POST /finances/reset | Requires password, confirmation and snapshot. Returns 204 after clearing the active ledger. A changed snapshot returns 409. Refresh and review the records again. |
| POST /finances/versions/{version_id}/restore | Requires password and confirmation RESTORE. Returns 204 on success, 409 if the current ledger contains instruments or rules, and 404 for expired or inaccessible versions. |

All writes require the signed-in session, origin checks and CSRF token. Reset reuses the account passphrase check and rate limit. The reset removes financial records, uploaded documents, linked schedules, personal grants, individual export requests and rules. It preserves login, family membership, household plans, contribution history, support tickets, model settings and other users’ data. Removed personal records are no longer shared. This is an active-database reset. Existing backups and downloaded files are outside its scope and restoring a pre-reset backup may bring records back. Account deletion remains a separate workflow.

### Mind map and recovery contract

The individual dashboard returns `map_records` for active instruments. Each row contains its owner-visible identifier, category, kind, optional asset parent, value or target, last recorded activity in the report period and next known forecast movement. The client groups these records using the same category rules as the entry forms. Existing dated events stay on their instrument. A linked mortgage has a single node under its property and remains a liability in net worth. Premiums, goals and payments do not increase asset value.

The family dashboard returns `branches` for active members and shared household records. It projects the same explicitly granted balance fields already used for shared items. A grant reveals its member attribution in this view. No personal record identifier, private asset link, payment history, policy file or unshared amount travels with a branch. Joint records replace linked personal duplicates. Revoked grants disappear on refresh. Family exports do not include the map.

Revision 0019 adds finance_version and finance_version_row. A reset saves a version and clears the personal ledger in one write transaction. Recovery versions include private attachments, linked instruments, schedules, ledger history, calculation rules and financial metadata. They do not contain sign-in credentials, export requests, family permissions or links to shared household plans. Restoring remaps generated numeric keys while preserving instrument IDs and relationships. Earlier resets cannot be recovered retroactively.

A version is available to its owner for exactly 30 × 24 hours after reset. Restoring does not restart that clock. The server denies access at expiry, removes expired rows on startup and runs cleanup hourly while online. Deleting an account cascades to its recovery versions. External backups have their own retention. Protect the database and backups as financial data, including the copies of uploaded files. Provision enough disk space for each reset.
