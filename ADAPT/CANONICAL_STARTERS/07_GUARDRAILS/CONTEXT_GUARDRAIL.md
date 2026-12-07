# CONTEXT_GUARDRAIL

STATUS: DRAFT
PROJECT: {{PROJECT_NAME}}
GUARDRAIL_ID: {{GUARDRAIL_ID_CONTEXT}}

## Enforcement Rule

Execution must not proceed with stale, superseded, or untraced context.

For only the eligible Initial Director designation stage of `Run Director intake`,
evaluate ACTION_PROMPT_DIRECTOR.md before ordinary pack triggers. Its traceable
human designation, governing hashes, history/state checks and two-file scope
are minimum setup evidence, never an ordinary unversioned pack. PASS requires
every condition; missing, conflicting, changed or reused evidence is
STOP_REQUIRED. This qualification authorizes no other action or pack reuse.

Before ordinary pack triggers, evaluate SOURCE_AUTHORITY_POLICY.md,
First-Promotion Initial Context Basis, for the exact first-promotion action.
PASS on that recorded basis requires every eligibility/scope/hash check; it is
not an override or a valid unversioned pack. Uncertain eligibility, reuse, changed
binding, adjacent action or unlawful partial-attempt recovery is STOP_REQUIRED.
All ordinary triggers and the no-override rule below apply outside these
separately bounded initial procedures and the eligible recovery assembly below.
After registration Context Steward uses its existing self-assembly rule against
the registered version; failed assembly never reopens the initial basis.

## Trigger Conditions

Ordinary Context Steward pack selection, assembly and refresh use only the
bounded current canonical preparation basis in CONTEXT_RULES.md. Do not demand
the pack being prepared as a prerequisite for that preparation. This supplies
no authority for the underlying task; all source, request, scope, approval,
history and other STOP requirements remain effective. First-promotion
pre-registration eligibility is unchanged and consumed authority cannot reopen.

Prospective FW-0006 recovery assembly only: evaluate GOVERNANCE_RULES.md,
Rule 14, "Purpose B completion: bounded recovery context assembly" before
ordinary pack triggers. Only its fully effective, installed, human-authorized
task may use the freshly verified canonical snapshot and hashed recovery basis
to build the recovery-only pack and record completion. This basis is not stale
ordinary context; it never permits ordinary execution. PASS is limited to that
exact assembly/write set and requires every eligibility/hash/scope check.
Missing evidence, changed hashes or failed eligibility is STOP_REQUIRED with
external refusal evidence and no canonical mutation. The no-override rule
remains absolute; outside this bounded procedure all ordinary triggers apply.
An archived recovery pack cannot satisfy ordinary context requirements.

- The active context pack does not reference a specific source truth version identifier from 01_SOURCE_TRUTH/SOURCE_TRUTH_VERSION_LOG.md
- One or more artifacts in the context pack are tagged to a superseded source truth version (i.e., a version that has been replaced by a newer entry in SOURCE_TRUTH_VERSION_LOG.md)
- A context pack is missing entirely for a non-trivial action (any action that mutates files, closes a business item, or produces a deliverable artifact)
- The declared context budget for the action exceeds the declared context window size for the model or role operating the workcell
- The context pack references documents that have been updated since the pack was built, and the pack has not been rebuilt to reflect those updates

## Outcome Types

### PASS

The context pack is present, references the current registered source truth, has matching required-artifact hashes and an explicit review of the actual latest Context Delta, and the context budget is within declared limits. This passes the context condition only; execution still requires independent live authority, scope, approvals and handoff checks.

### WARN

An unrelated historical artifact may be excluded with a recorded impact review while every required input remains complete, current and hash-verified. Declare the limitation in the output and next handoff. WARN cannot permit a stale required artifact, a superseded authoritative source, a missing required input or an unreviewed latest delta.

### STOP_REQUIRED

The context pack is stale (references a superseded source truth version), untraced (no source truth version reference), or missing for a non-trivial action. The AI agent must stop immediately, record GAP-T11 in 02_DIRECTOR_LANE/GAP_REGISTER.md, and request the Context Steward to rebuild the context pack before any execution resumes. Do not produce deliverable artifacts under stale or untraced context.

## AI Behavior When Fired

| Outcome | AI Must | Record In | Route To |
|---------|---------|-----------|----------|
| PASS | Proceed with bounded action | — | — |
| WARN | Proceed with declared limitations; document all known gaps | Active work log; next handoff artifact in 06_HANDOFFS/ACTIVE/ | Director (informational) |
| STOP_REQUIRED | STOP. Do not execute the action. Record GAP-T11. Request context pack rebuild. | 02_DIRECTOR_LANE/GAP_REGISTER.md (entry: GAP-T11); 06_HANDOFFS/ACTIVE/ | Context Steward; Director lane |

## Override Requirements

There is no override for this guardrail. Stale or untraced context is never acceptable for execution. A new context pack must be generated by the Context Steward before any execution can resume. A Director may not authorize execution under stale context — the enforcement is absolute.

## References

- `10_CONTEXT_ECONOMY/` — context pack storage, context budget declarations, and context stewardship artifacts
- `01_SOURCE_TRUTH/SOURCE_TRUTH_VERSION_LOG.md` — authoritative list of source truth versions; used to validate context pack currency
- `02_DIRECTOR_LANE/GAP_REGISTER.md` — where GAP-T11 (stale/missing context) entries are recorded
- `06_HANDOFFS/ACTIVE/` — where blocked handoffs are emitted when context is invalid
- `00_FRAMEWORK/GOVERNANCE_RULES.md` — framework-level context economy rules
