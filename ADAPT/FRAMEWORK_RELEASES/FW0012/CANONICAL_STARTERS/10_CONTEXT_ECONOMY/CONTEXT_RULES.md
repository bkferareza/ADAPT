# Context Rules

STATUS: DRAFT
PROJECT: {{PROJECT_NAME}}

## Purpose

These rules govern how context is assembled, used, validated, and retired within this ADAPT instance. All workcells and the Director must comply with these rules. The Context Steward is responsible for enforcing them during context pack assembly.

---

## Rule 1 â€” Context Pack Required

Every bounded ADAPT action requires a context pack assembled by the Context Steward, except for the exact preparation bases below. Ad-hoc context pulled directly from memory or training knowledge is not permitted as the basis for ADAPT actions.

For only the eligible Initial Director designation stage of `Run Director intake`,
ACTION_PROMPT_DIRECTOR.md supplies minimum setup evidence and the exact two-file
boundary instead of an ordinary context pack. Its single decision row records
the identity delta and human completion, qualifying Rule 9 for this stage only.
This is not a pack, general intake permission or a first-promotion approval.

The separate first-promotion basis is SOURCE_AUTHORITY_POLICY.md, First-Promotion
Initial Context Basis, for its eligible Director promotion and required completion
evidence only. It is not a context pack. Rule 2 applies to every ordinary pack,
including the first pack built by Context Steward after version registration
using its existing self-assembly rule. No underlying task is exempted.

### Ordinary Context Steward preparation basis

The Context Steward's bounded selection, assembly or refresh of a pack uses the
current canonical state, registered source, actual current request and existing
role/scope permissions as its preparation context. It does not require the new
pack it is supposed to produce. The request must be a unique ACTIVE handoff
addressed to Context Steward or an applicable human-issued registry command
meeting that command's own prerequisites; a terminal handoff is historical
provenance only. Missing source, uncertain authority/scope, conflicting requests,
unresolved blockers applicable to preparation, or absent required artifacts still
require STOP and routing. Preparation does not repair inconsistent state.

This basis covers the first ordinary pack after completed source registration,
and later ordinary preparation or refresh following completed actions. The
first-promotion procedure remains the sole pre-registration basis. Its consumed
authorization is neither required nor reusable for a later independently lawful
request. A new request has its own current authority and scope; completed
handoffs and exhausted initial authorizations remain terminal.

Preparation changes only the context/index/staleness records, actual Context
Delta, evidence and delivery handoff allowed by existing permissions. It does
not approve the requested action, change assignments, mint product/governance
mutation authority, fabricate ActiveWorkcell/ActiveHandoff bindings or reopen a
STOP. The consuming lane verifies its own live authority, scope, approvals,
handoff status and context freshness immediately before execution. A fresh pack
is necessary context, not sufficient execution authorization.

## Rule 2 â€” Source Truth Version Reference

Prospective FW-0006 qualification to Rules 1, 4, 7 and 9: only the fully
eligible, effective procedure in GOVERNANCE_RULES.md, Rule 14, "Purpose B
completion: bounded recovery context assembly" defines recovery self-assembly,
selection of explicitly hashed historical evidence, external refusal recording
without canonical write authority, and CP/CD/completion ownership. It preserves
current registered source requirements and stale ordinary context invalidity.
It authorizes no ordinary Context Steward dispatch or operational execution.

Context packs must reference a specific source truth version from SOURCE_TRUTH_VERSION_LOG.md. Unversioned context is not valid.

## Rule 3 â€” Scope Declaration

Context packs must declare scope explicitly: which items are included and which are excluded. An undeclared exclusion is a gap, not a valid omission.

## Rule 4 â€” Stale Context Detection

Stale context must be detected and excluded before use. See STALE_CONTEXT_REGISTER.md for known stale items. If a context pack includes a known stale required item, it must be rebuilt before the action proceeds. Recheck the current registered source and required-artifact hashes at consumption; an assembly date alone is not freshness proof. Record the actual latest CD-ID reviewed as REVIEWED_CONTEXT_DELTA and bind its artifact in the pack's File Integrity table. A later unreviewed delta or a changed required hash requires refresh. An unrelated change may be excluded only with its documented impact review; required-input staleness cannot be waived.

## Rule 5 â€” Size Classification

Context size must match the action type. Oversized context inflates token cost and risk; undersized context produces incomplete actions. See CONTEXT_BUDGETS.md for size tier definitions and selection guidance.

## Rule 6 â€” Invalidation on Version Supersession

Context packs must be invalidated when their source truth version is superseded. A context pack referencing a superseded source truth version must be marked SUPERSEDED in CONTEXT_INDEX.md and rebuilt before further use.

## Rule 7 â€” Gap Recording on Missing Context

Missing context must be recorded as GAP-T11 in the Gap Register. Missing context does not authorize inference from training knowledge. If a required artifact is not available, the action must be paused and the gap reported to the Director.

## Rule 8 â€” Context Steward Does Not Execute

The Context Steward does not execute implementation work. Its responsibility is limited to selecting, assembling, scoping, and validating context packs. Execution remains with the assigned workcell.

## Rule 9 â€” Context Delta on Completion

After an action is completed, the executing workcell must produce a Context Delta documenting what changed. The Context Delta must be attached to the outbound handoff so downstream lanes receive updated context.

## Rule 10 â€” Prior Cycle Context Not Valid Without Refresh

A context pack from a prior cycle is not valid for a new cycle without a refresh. Context packs do not carry over between milestones or cycles unless explicitly re-validated against the current source truth version.


## FW-0012 shared references

For an explicitly operator-selected SHARED_RUNTIME instance only, the omitted
HUMAN_APPROVAL_GATES.md source is obtained from the exact bound installed runtime:
adapt-framework://contracts/ADAPT-FW-0012/bounded-validation.
The local .adapt-framework.json and external trusted binding must agree on version,
manifest identity, capabilities and arrangement. A version/hash/arrangement mismatch,
unavailable runtime or divergent local source causes STOP, never fallback.
Record/retain the selected immutable source identity when assembling context.
This changes resource location only: all original approval gates, context freshness,
workcell authority, mutation permission, handoff and STOP obligations still apply.
A retrieved contract is not an approval, filled report or evidence of readiness.
STANDALONE and all issued FW-0011 instances retain their original local references.
