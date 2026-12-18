# Requirement Section Map

STATUS: DRAFT
VERSION: {{ADAPT_VERSION}}
PROJECT: {{PROJECT_NAME}}
SOURCE_TRUTH_VERSION: {{SOURCE_TRUTH_VERSION}}

## Purpose

Maps each requirement to its source location in the promoted source truth document. Provides traceability from requirement back to document section.

## Section Map

| REQ-ID | Document | Section | Page/Line | Section Title | Summary | Notes |
|--------|----------|---------|-----------|---------------|---------|-------|
<!-- EXAMPLE: | REQ-001 | {{SOURCE_DOCUMENT}} | 3.2 | 14 | User Authentication | Users must authenticate before accessing any protected resource | See also REQ-002 for password policy | -->

## Notes

- Document column references the promoted source truth document name
- Section column uses the document's own section numbering
- Page/Line is best-effort; use line numbers for plain text, page numbers for Word/PDF
- This map is updated whenever new requirements are extracted from the source truth

## Qualified promotion

After promotion map each derived ID to its exact candidate line and via the qualification annex to every original locator. Check the reverse map including duplicates, merges and splits.
