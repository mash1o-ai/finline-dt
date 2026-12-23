# Documents page

**BR-05 · Milestone 2 · Frozen planning baseline v0.6**

Part of [Verified document imports](05-verified-imports.md). Instruments come from the [financial inventory](01-financial-inventory.md).

## User workflow

**Current pilot · 23 December 2026.** Search by filename and filter by record or type. General uploads require one owned record and a UTF-8 text file or searchable, unlocked PDF up to 2 MB and 30 pages. Create a purchase, insurance or credit card record inline if needed. A new record is empty until financial confirmation. Structured holdings also accept CSV with up to 500 positions. Previewing a portfolio or new payslip is transient. Confirmation stores one original under the first eligible holding or salary record. Separate uploaded statements can also be reviewed for payroll.

Use [document plans](05-verified-imports.md#reviewed-document-workflows) to review the proposed cash effects. Moving the file leaves earlier financial effects on their original record. Deleting the file removes indexed evidence while confirmed plans, reminders, balances and offers persist. Use a single source per warranty. In-app reminders require opening Home or Calendar.

### Target workflow beyond the pilot

The advisor entry point and arbitrary page selection below remain planned. Structured eCAS uses the single-original rule above.

After upload and instrument linking, show extraction and indexing status. Offer [document Q&A](13-document-rag.md) and an [advisor chat entry point](07-financial-assistant.md#advisor-chatbot) scoped to the file. Applying extracted fields requires a separate confirmation.

- Provide a private Documents page in the Individual Dashboard where users can find, upload, view and manage documents. Show the document name and type, linked instrument, upload date, and review status. Support filtering by instrument and document type.
- Start an upload from the Documents page or the instrument's detail view. Preselect the instrument when uploading from its detail view and let the user verify it. When uploading from Documents, require the user to select an existing instrument or create one first.
- Every saved document links to exactly one specific instrument record. One instrument can have many documents. For a consolidated statement, require the user to select the applicable pages or separately upload the portions for each instrument. Do not silently attach it to several records. An incomplete upload stays pending and cannot appear as a saved document or update financial data.
- Show linked documents on the instrument's detail page. Allow authorized corrections to a link after confirmation and preserve its change history. If extracted values were already accepted, flag them for review before moving any values to the corrected instrument.
- Keep documents private by default. Sharing an instrument with family grants no access to its documents or their titles. Apply document access rules to viewing, downloading and extraction review. Before deleting an instrument with documents, require explicit handling of the attachments under the retention policy so no saved document is orphaned.

## Acceptance criteria

- Upload a home loan statement from its instrument page. Verify it appears in Documents and on that home loan, with no link to another loan.
- Start an upload from Documents without selecting an instrument. Verify it cannot be saved. Create or select a specific record and confirm the link before saving.
- Upload a statement for a shared instrument. A family member can see the shared instrument but cannot see or download the attached statement.

## Open decisions

Confirm hosted limits, upload expiry, other provider layouts and retention before public deployment.
