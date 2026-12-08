# Planning Rules

STATUS: DRAFT
PROJECT: {{PROJECT_NAME}}

## Purpose

These rules govern the Planning Lane within this ADAPT instance. The Planning Lane produces recommendations and sequences — it does not approve its own output or make product decisions.

---

## Rule 1 — Planning Recommends; Director Approves

Planning must not approve its own output. All planning outputs (milestone plans, roadmaps, capacity models, sequencing recommendations) must be submitted to the Director as a handoff. The Director decides what to approve.

## Rule 2 — Capacity Must Be Considered

Planning must not over-assign work. Each workcell's available capacity (see CAPACITY_MODEL.md) must be checked before recommending assignments for a milestone. Overextension must be flagged, not silently ignored.

Read the Director-approved WIP declaration from existing WORKCELL_REGISTRY.md Notes: a positive integer limit on simultaneous active work packages, its decision reference, applicable workcell/resource owner and concurrency basis. Record shared-owner availability in hours and any owner-level concurrency constraints in CAPACITY_MODEL.md Notes. Planning reads these declarations; it cannot create policy by changing Director registers. When no policy is declared, report `POLICY_UNAVAILABLE`. A malformed, incomplete, nonpositive, noninteger or conflicting declaration is `POLICY_INVALID`. Do not infer a limit from available hours, role count, an assumed default or unlimited capacity. Where WIP validation is required, either status prevents an approval-ready capacity finding or assignment; report the missing decision to the Director.

Count carry-over plus proposed simultaneous work packages against each applicable declared limit; reject a projection above the limit. Aggregate by the actual shared human/resource owner: count each distinct WP-ID and its estimated hours once, and count the owner's available hours once across workcells. Multiple roles or duplicated references do not multiply availability or effort. Conflicting estimates or ownership must be resolved before claiming validated capacity. This accounting does not authorize merging role boundaries or assignments.

## Rule 3 — QA and Integration Are Planned In, Not Dumped at the End

QA and Integration work must be planned into the milestone timeline with explicit sequencing. Planning must not produce a milestone plan that assigns all QA and Integration tasks to the final period of the milestone.

Identify integration responsibility separately from dedicated staffing. Full ADAPT and any applicable mandatory Integrator requirement need active registered Integrator coverage with the relevant assigned scope. Only the narrow alternative in MINIMAL_VIABLE_ADAPT_MODE.md may cover eligible Lite integration without a dedicated workcell. Verify its Director decision names the responsible existing lane/person, exact authority and scope, handoff ownership, and validation/evidence duties. Missing or inapplicable coverage is a critical gap, not a reason to create or assign a workcell automatically. Backend API-contract handoff, QA requirements, Director authority and Human Gate 4 remain mandatory; a read-only, API-only or M01 label grants no exemption.

## Rule 4 — Read Source Truth, Gap Register, and Blocker Register First

Before making planning recommendations, Planning must read the current source truth version, the GAP_REGISTER.md, and the BLOCKER_REGISTER.md. Planning based on stale or incomplete information is a governance violation.

## Rule 5 — Account for Dependencies

Planning must account for dependencies between business items and workcells. See DEPENDENCY_MAP.md in 02_DIRECTOR_LANE/ and DEPENDENCY_SEQUENCES.md in this section. Work must not be scheduled in violation of a known dependency.

## Rule 6 — Milestones Must Have Verifiable Completion Criteria

Every milestone must have clear, verifiable completion criteria recorded in MILESTONE_REGISTER.md. A milestone without testable completion criteria cannot be approved by the Director.

## Rule 7 — Flag Overextension Risk

Planning must flag overextension risk when detected — see OVEREXTENSION_RISK_REPORTS.md. Overextension must be surfaced to the Director before the milestone plan is finalized.

## Rule 8 — Submit Outputs as Handoffs

Planning outputs must be submitted to the Director as a handoff (routed via 06_HANDOFFS/ACTIVE/). Planning does not publish its output directly to workcells without Director approval.

## Rule 9 — Approved Outputs Are Recorded in DECISION_LOG.md

Approved planning outputs are recorded by the Director in DECISION_LOG.md. Planning does not write to DECISION_LOG.md directly.

## Rule 10 — Planning Must Not Mutate Source Code or ADAPT Control Artifacts

Planning must not modify application source code, source truth documents, or ADAPT control artifacts (e.g., WORKCELL_REGISTRY.md, PROJECT_CONTROL_PLANE.md). Planning writes only to its own lane artifacts and to handoffs, except for explicitly scoped dependency records in `02_DIRECTOR_LANE/DEPENDENCY_MAP.md` already permitted by `MUTATION_PERMISSION_MATRIX.md`. This exception grants no write authority over other Director registers, source truth, approvals or assignments. Existing `CONTROL_PLANE_SCHEMA.md` field-class permissions and delegations remain unchanged.
