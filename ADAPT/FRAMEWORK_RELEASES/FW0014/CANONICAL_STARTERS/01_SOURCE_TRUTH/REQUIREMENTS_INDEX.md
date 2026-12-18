# Requirements Index

STATUS: DRAFT
VERSION: {{ADAPT_VERSION}}
PROJECT: {{PROJECT_NAME}}
SOURCE_TRUTH_VERSION: {{SOURCE_TRUTH_VERSION}}

## Purpose

Index of extracted candidates and accepted requirements. DRAFT records are pending Director review; only ACTIVE requirements are accepted and available for workcell assignment. Source promotion does not make every extracted requirement ACTIVE.

## Requirements

| REQ-ID | Section | Description | Priority | Source Document | Source Version | Status | Notes |
|--------|---------|-------------|----------|-----------------|----------------|--------|-------|
<!-- EXAMPLE: | REQ-001 | 3.2 User Authentication | Users must be able to log in with email and password | HIGH | {{SOURCE_DOCUMENT}} | SOURCE_TRUTH_V0.1 | ACTIVE | Linked to AC-001, AC-002 | -->

## Status Values

- DRAFT: Extracted but not yet reviewed by Director
- ACTIVE: Accepted and available for workcell assignment
- SUPERSEDED: Replaced by a newer requirement version
- DEFERRED: Acknowledged but not scheduled for current milestone
- REMOVED: Out of scope; recorded for traceability

## Priority Values

HIGH / MEDIUM / LOW / MUST_HAVE / SHOULD_HAVE / COULD_HAVE

## Notes

All requirement IDs follow format REQ-NNN. Requirements must be traceable to a section in the source truth document via REQUIREMENT_SECTION_MAP.md.

## Qualified promotion

Trace each derived obligation to the approved candidate and its original line references in the annex. Keep exclusions outside implementation scope. Promotion alone leaves requirements DRAFT.
