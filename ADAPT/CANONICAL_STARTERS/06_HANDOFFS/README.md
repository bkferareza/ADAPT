# Handoffs

STATUS: DRAFT
PROJECT: {{PROJECT_NAME}}

## Purpose

This folder manages handoff artifacts — structured transfers of work, evidence, and state between ADAPT lanes. Handoffs are the primary mechanism by which bounded actions are chained.

## Subfolders

- **ACTIVE/** — handoffs currently in transit (emitted but not yet consumed)
- **CONSUMED/** — handoffs that have been received and acted upon
- **ARCHIVE/** — handoffs from closed or superseded work items

## Handoff Lifecycle

1. A lane completes its bounded action and emits a handoff to ACTIVE/
2. The receiving lane reads the handoff, validates authority, and begins its bounded action
3. Upon completion, the handoff is moved to CONSUMED/ and the lane emits its own handoff
4. Consumed handoffs from closed milestones are archived to ARCHIVE/ by the Janitor

CONSUMED and ARCHIVE are terminal for that handoff identity. Do not change its
status back to ACTIVE, copy it into ACTIVE/, replay its action or reuse its ID.
A later action or context request uses a new unique handoff under independently
valid current authority and scope. The earlier handoff, evidence and Context
Delta remain durable history and may be referenced as provenance, not authority.

## Rules

- A lane must not begin work without an active handoff in ACTIVE/, except where an applicable registered direct command explicitly permits entry; that command's own prerequisites and scope still apply.
- A lane must emit a new handoff before stopping (even if just to report a block)
- Silent continuation beyond the next handoff boundary is forbidden
- Handoffs must reference the source truth version and active context pack

For Context Steward pack preparation, the current request and canonical
self-assembly basis in CONTEXT_RULES.md identify what is to be prepared; the
not-yet-created delivery pack is not a prerequisite for preparing itself. A
completed request is discharged once, and delivery is a new handoff. Neither a
context request nor its fresh delivery grants the underlying action authority.
