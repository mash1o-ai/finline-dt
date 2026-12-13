# Document analysis with retrieval and citations

**BR-13 · Milestone 2 · Frozen planning baseline v0.6**

## Requirements

- Index supported files after they are saved against one instrument. Show indexing status and partial coverage when scanned, encrypted, or unsupported content cannot be read.
- Use retrieval-augmented generation (RAG) to answer from authorized passages. Default to the selected file or instrument. Cite the document and page or section, and flag missing or inconsistent evidence.
- Apply document permissions to retrieval, citations, and previously derived excerpts. Remove revoked or deleted content from subsequent retrieval. Treat document text as evidence and give it no ability to grant access or perform actions.
- Keep answers read-only. Send proposed field changes through verified import review. Use the model and external processing controls in BR-14.

## Acceptance criteria

- Index a statement with its EMI on page 2 and no early-closure fee. Ask about both. Cite page 2, flag the missing fee, and leave the loan unchanged.
- Share a loan but keep its statement private. Query as another family member. Return no private text, citations, or derived excerpts.
- Upload a supported document with an unreadable page. Identify partial or failed indexing and avoid citing unreadable content.

## Open decisions

Confirm file formats, OCR languages, indexing limits, and local model capabilities.
