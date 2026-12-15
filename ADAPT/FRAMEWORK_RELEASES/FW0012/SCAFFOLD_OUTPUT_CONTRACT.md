# SCAFFOLD OUTPUT CONTRACT

## Purpose

This file defines the complete folder and starter-file contract for a generated external ADAPT instance.

Project-specific ADAPT state must be written under {{ADAPT_INSTANCE_PATH}}, not into ADAPT_FRAMEWORK and not into PROJECT_FOLDER by default.

## Required Instance Structure

The generated instance must include:

```text
{{ADAPT_INSTANCE_PATH}}/ADAPT/00_FRAMEWORK/
{{ADAPT_INSTANCE_PATH}}/ADAPT/01_SOURCE_TRUTH/
{{ADAPT_INSTANCE_PATH}}/ADAPT/02_DIRECTOR_LANE/
{{ADAPT_INSTANCE_PATH}}/ADAPT/03_WORKCELLS/
{{ADAPT_INSTANCE_PATH}}/ADAPT/04_INTEGRATION/
{{ADAPT_INSTANCE_PATH}}/ADAPT/05_VALIDATION/
{{ADAPT_INSTANCE_PATH}}/ADAPT/06_HANDOFFS/
{{ADAPT_INSTANCE_PATH}}/ADAPT/07_GUARDRAILS/
{{ADAPT_INSTANCE_PATH}}/ADAPT/08_TEMPLATES/
{{ADAPT_INSTANCE_PATH}}/ADAPT/09_CHALLENGE_LANE/
{{ADAPT_INSTANCE_PATH}}/ADAPT/10_CONTEXT_ECONOMY/
{{ADAPT_INSTANCE_PATH}}/ADAPT/11_ONBOARDING/
{{ADAPT_INSTANCE_PATH}}/ADAPT/12_JANITOR/
{{ADAPT_INSTANCE_PATH}}/ADAPT/13_PLANNING/
{{ADAPT_INSTANCE_PATH}}/ADAPT/14_MEMORY_BANK/
{{ADAPT_INSTANCE_PATH}}/ADAPT/15_COMMANDS_AND_DRIVERS/
```

## Required Starter Files

### 00_FRAMEWORK

* ADAPT_FRAMEWORK.md
* GOVERNANCE_RULES.md

  Copy the complete canonical file, including Rule 14's bounded
  external recovery/escalation entry, Purpose B completion: bounded recovery
  context assembly, and their activation gates. Copy the relevant context,
  guardrail, mutation and STOP cross-references with their canonical files.
  Existing templates and governance paths remain sufficient. Proposed FW-0006
  scaffolds also receive the disabled prototype payload described below;
  no historical recovery evidence is supplied. Do not maintain
  a separate recovery rule or populate historical blockers, OPEN gaps or approvals.
* ROLE_MODEL.md
* ARTIFACT_STANDARDS.md
* GLOSSARY.md
* SOURCE_AUTHORITY_POLICY.md

### 01_SOURCE_TRUTH

* REQUIREMENTS_INDEX.md
* BUSINESS_ITEMS.md
* REQUIREMENT_SECTION_MAP.md
* ACCEPTANCE_CRITERIA.md
* OPEN_QUESTIONS.md
* SOURCE_TRUTH_VERSION_LOG.md

### 02_DIRECTOR_LANE

* DIRECTOR_IDENTITY.md
* PROJECT_CONTROL_PLANE.md
* INTAKE_REGISTER.md
* WORKCELL_REGISTRY.md
* LANE_ASSIGNMENT_MATRIX.md
* DEPENDENCY_MAP.md
* GAP_REGISTER.md
* BLOCKER_REGISTER.md
* DECISION_LOG.md
* ACCEPTED_WORK_REGISTER.md
* CARRY_OVER_REGISTER.md

### 03_WORKCELLS

If no onboarding command exists, create:

* README.md
* ROLE_WORKCELL_BLUEPRINTS.md

README.md must say:

```text
No real person-owned workcells have been onboarded yet.
Use: Onboard {{IDENTITY}} as {{ROLE}}.
```

Do not create a real person-owned workcell unless a valid onboarding command was provided.

Whenever onboarding creates a real workcell, its `DEFAULT_AGENT_BLUEPRINT.md` must satisfy the detailed blueprint contract below.

### 04_INTEGRATION

* INTEGRATION_CONTRACTS.md
* API_CONTRACTS.md
* UI_BE_CONTRACTS.md
* PIPELINE_STATUS.md
* MERGE_READINESS.md
* RELEASE_READINESS.md
* INTEGRATION_GAPS.md

### 05_VALIDATION

* QA_STRATEGY.md
* TEST_CASE_INDEX.md
* DEFECT_REGISTER.md
* VALIDATION_EVIDENCE.md
* REGRESSION_RISK_MAP.md
* SIGNOFF_REGISTER.md

### 06_HANDOFFS

* README.md
* ACTIVE/README.md
* CONSUMED/README.md
* ARCHIVE/README.md

### 07_GUARDRAILS

* SCOPE_GUARDRAIL.md
* CONTEXT_GUARDRAIL.md
* EVIDENCE_GUARDRAIL.md
* CONTRACT_GUARDRAIL.md
* MUTATION_GUARDRAIL.md
* QA_INDEPENDENCE_GUARDRAIL.md
* HANDOFF_GUARDRAIL.md

### 08_TEMPLATES

Include all required ADAPT templates, including:

* ACTION_PROMPT_ROLE_IDENTITY_TEMPLATE.md
* DEFAULT_AGENT_BLUEPRINT_TEMPLATE.md
* WORKFLOW_CUSTOMIZATION_TEMPLATE.md
* EFFECTIVE_WORKFLOW_TEMPLATE.md
* GUARDRAIL_BINDINGS_TEMPLATE.md
* WORKFLOW_CHANGE_REQUEST_TEMPLATE.md
* WORKFLOW_CHANGE_LOG_TEMPLATE.md
* WORKCELL_IDENTITY_TEMPLATE.md
* SCOPE_CONTRACT_TEMPLATE.md
* HANDOFF_TEMPLATE.md
* EVIDENCE_REPORT_TEMPLATE.md
* GAP_TEMPLATE.md
* BLOCKER_TEMPLATE.md
* CONTEXT_PACK_TEMPLATE.md
* CONTEXT_DELTA_TEMPLATE.md
* VALIDATION_REPORT_TEMPLATE.md

Templates must use double-brace placeholders and must not contain archived or test identities.

`DEFAULT_AGENT_BLUEPRINT_TEMPLATE.md` must encode the detailed per-agent structure and validity rules below. Any generated role-specific blueprint used to instantiate a workcell must meet the same depth requirement.

## Detailed Default Agent Blueprint Contract

Every generated `DEFAULT_AGENT_BLUEPRINT.md` must define every default agent required for its role by `WORKCELL_ONBOARDING_CONTRACT.md`.

A generated `DEFAULT_AGENT_BLUEPRINT.md` is invalid if it only lists agent names. The scaffold must produce full per-agent definitions.

Each agent definition must use this exact structure:

```md
## {{AGENT_NAME}}

### Purpose

Describe what this agent is responsible for.

### Inputs

List required artifacts, context, or files this agent must read.

### Actions

List what this agent does during execution.

### Outputs

List artifacts, notes, reports, updates, or handoffs this agent produces.

### Boundaries

List what this agent must not do.

### Stop Conditions

List when this agent must stop and create/recommend a gap or blocker.

### Evidence Produced

List evidence this agent contributes to the workcell output.

### Next Handoff

Describe where the work usually goes next.
```

For every required agent:

* `Purpose` must state the agent's role-specific responsibility.
* `Inputs` must identify the accepted artifacts, context, contracts, evidence, or files needed by that agent.
* `Actions` must identify the analysis, decisions, checks, implementation, routing, or reporting performed by that agent.
* `Outputs` must identify concrete artifacts, updates, reports, decisions, or handoffs.
* `Boundaries` must include the authority and mutation limits that apply to the agent and role.
* `Stop Conditions` must identify missing source truth, context, authority, evidence, ownership, dependencies, or safe execution conditions that require a gap or blocker.
* `Evidence Produced` must identify concrete, reviewable evidence contributed by that agent.
* `Next Handoff` must identify the usual receiving agent, workcell, or governance lane and the information passed.

The generated text must be specific to both the role and the named agent. Do not use generic filler such as:

* `Perform role task.`
* `Read required files.`
* `Produce output.`
* `Follow rules.`

The generated blueprint must incorporate all role-specific agents, focus areas, boundaries, independence rules, routing requirements, and handoff requirements from `WORKCELL_ONBOARDING_CONTRACT.md`.

Before scaffold or onboarding completion, validate that every required agent has all eight populated sections and that the content is role-specific. If the AI cannot generate full role agent definitions, it must stop and report:

`ROLE_AGENT_BLUEPRINT_DEPTH_FAILURE`

### 09_CHALLENGE_LANE

* CHALLENGE_IDENTITY.md
* CHALLENGE_REGISTER.md
* CHALLENGE_REPORT_TEMPLATE.md

### 10_CONTEXT_ECONOMY

* CONTEXT_RULES.md
* CONTEXT_BUDGETS.md
* CONTEXT_INDEX.md
* STALE_CONTEXT_REGISTER.md
* CONTEXT_PACKS/
* CONTEXT_DELTAS/
* CONTEXT_SUMMARIES/

### 11_ONBOARDING

* ONBOARDING_RULES.md
* ROLE_TO_WORKCELL_MAP.md
* ONBOARDING_REQUESTS.md
* ONBOARDING_REPORTS.md

Onboarding behavior and generated workcell files must conform to WORKCELL_ONBOARDING_CONTRACT.md.

### 12_JANITOR

* JANITOR_RULES.md
* STALE_ARTIFACT_REGISTER.md
* ARCHIVE_CANDIDATES.md
* CLEANUP_REPORTS.md
* COMPACTION_SUMMARIES.md

### 13_PLANNING

* PLANNING_RULES.md
* MILESTONE_REGISTER.md
* CAPACITY_MODEL.md
* MILESTONE_PLANS.md
* WORKCELL_ROADMAPS.md
* OVEREXTENSION_RISK_REPORTS.md
* DEPENDENCY_SEQUENCES.md

### 14_MEMORY_BANK

* REFERENCES_INDEX.md
* NOTES.md

Memory Bank content is reference-only and is not live source authority.

### 15_COMMANDS_AND_DRIVERS

* COMMAND_REGISTRY.md
* COMMAND_SYNTAX.md
* COMMAND_ROUTING_MATRIX.md
* CONTROL_PLANE_SCHEMA.md
* ACTION_PROMPT_MASTER.md
* ACTION_PROMPT_DIRECTOR.md
* ACTION_PROMPT_CONTEXT_STEWARD.md
* ACTION_PROMPT_ONBOARDING.md
* ACTION_PROMPT_PLANNING.md
* ACTION_PROMPT_WORKCELL.md
* ACTION_PROMPT_INTEGRATOR.md
* ACTION_PROMPT_QA.md
* ACTION_PROMPT_JANITOR.md
* ACTION_PROMPT_CHALLENGE.md
* MUTATION_PERMISSION_MATRIX.md
* HUMAN_APPROVAL_GATES.md
* STOP_RULES.md
* CONTEXT_BUDGET_POLICY.md
* EVIDENCE_STANDARD_BY_ROLE.md
* MINIMAL_VIABLE_ADAPT_MODE.md

## Required Tooling Distribution

New instances also contain `ADAPT/TOOLS/` (alongside the sixteen governance
directories), copied verbatim from the framework's `TOOLS/`, not generated.

* TOOLS/adapt.py
* TOOLS/supporting_modules/__init__.py
* TOOLS/supporting_modules/operator.py
* TOOLS/supporting_modules/state_reader.py
* TOOLS/supporting_modules/instance_inventory.json
* TOOLS/README.md
* TOOLS/MANIFEST.json

The same manifest's `instance_files` maps instance-relative paths to source SHA256:

* VALIDATION/recovery_preflight.py
* VALIDATION/recovery_assembly.py
* VALIDATION/recovery_runtime.py
* VALIDATION/recovery_structural.py
* VALIDATION/recovery_supervised.py
* VALIDATION/recovery_authority.py
* VALIDATION/recovery_plan_review.py
* VALIDATION/recovery_execution.py
* VALIDATION/recovery_operational.py

Copy only these allowlisted VALIDATION files, preserving source bytes and relative
layout. Required dependencies are the nine sibling modules and existing
TOOLS/supporting_modules/operator.py, state_reader.py and instance_inventory.json;
all use Python 3.10+ standard library. Both modes deliver identical payloads.
The packaged instance inventory lists these files and VALIDATION directory.
Framework-anchored `distribute_tools.py --verify` checks all payload hashes and
the distributed manifest itself, refusing absent or changed files. Doctor checks
inventory presence; hash verification requires the explicit distribution verifier.

Both MODE_A and MODE_B inherit the Rule 14 HUMAN_SUPERVISED
authorization contract from the canonical governance starter. Neither mode
requires GitHub approval infrastructure, Windows authentication/host enrollment,
or external trust-policy configuration. Explicit human maintenance authorization,
plan review, applicable governance gates and evidence remain required; distribution
grants no canonical writes or recovery action approval. Keep the
complete nine-module recovery payload and existing distribution verification.

FW-0006 release evidence is VALIDATION/FW0006_RELEASE.md at framework source.
The effective version comes only from FRAMEWORK_LEARNING_REGISTER.md. The original writers remain synthetic-only. The separate operational entry
requires explicit human approval captured through normal ADAPT interaction and
separately governed release/installation/adoption. No isolated process/account,
TrustedHost or external authentication service is required. Test responses are
fixtures, never predefined approvals in a fresh scaffold. Module presence
does not confer operational recovery. Keep runtime refusal unchanged; never seed
historical blockers, exhausted handoffs, approval/capability fixtures or locks.

MANIFEST.json declares all runtime/documentation file SHA256 hashes. The scaffold
must execute the tooling distribution and verification steps specified in
SCAFFOLD_WORKFLOW_AGENT.md before reporting completion. No separate operator copy
is required. Running operator commands remains optional. Existing instances are
never migrated automatically.

Additional canonical starters:

* 08_TEMPLATES/OPERATOR_BINDING_TEMPLATE.md
* 15_COMMANDS_AND_DRIVERS/TOOLING_DECISION_CONTRACT.md

## Population Rules

* Populate project facts only from the project document or other explicitly accepted source truth.
* Record missing facts in OPEN_QUESTIONS.md and GAP_REGISTER.md.
* Do not invent identities, requirements, stack choices, approvals, or implementation state.
* Do not create application source code as an ADAPT starter artifact.
* Do not copy historical generated state into a new instance as current project truth.
* Ensure generated onboarding artifacts follow WORKCELL_ONBOARDING_CONTRACT.md.


## FW-0012 resource arrangements

# FW-0012 Resource Resolution Contract

Status: RELEASE CONTRACT. No existing-instance adoption implied.
Base: unchanged ADAPT-FW-0011. Use is restricted to explicitly operator-selected
instances with frameworkUse=EXPLICIT_OPERATOR_SELECTION.

Resource resolution arrangement is distinct from deployment, routing and
initialization modes. Two arrangements are supported: STANDALONE and SHARED_RUNTIME.
STANDALONE preserves all local canonical framework/tooling files and operational
independence. SHARED_RUNTIME requires an explicitly declared FW-0012,
exact resource-manifest SHA256, compatible runtime capabilities and local
.adapt-framework.json matching the external trusted launch binding.

Only these local files may be omitted in SHARED_RUNTIME:
- 15_COMMANDS_AND_DRIVERS/HUMAN_APPROVAL_GATES.md
- TOOLS/supporting_modules/__init__.py

The approval-gates source is consumed from the pinned installed runtime by the
bounded-validation interface and by the existing local governing-input reader.
The remaining local supporting_modules directory is a Python namespace package;
its initializer has no operational logic. All other inventory files remain local.
The FW-0012 operator, tooling verifier and canonical inventory explicitly
recognize these exact omissions. No omission of other immutable files is implied.

Shared canonical resources have precedence solely for the declared omission.
Divergent local copies fail closed; existing customizations are never overwritten.
Missing/incompatible runtimes, versions, manifests, capabilities or bindings cause
STOP with no fallback or instance mutation. STANDALONE tools do not
require the runtime for their normal local operation.

Control Plane, source truth, requirements, business items, acceptance criteria,
decisions, approvals, workcell identities, scopes, customized workflows, context,
handoffs, evidence, operation journals and all materialized artifacts stay local.
Shared form sources are never filled reports or authority records.
Approval, execution, mutation, handoff, context-freshness and recovery semantics
are unchanged. Source-promotion/intake writers remain local, not extracted.
Read-through of the immutable approval-gates input adds no writable path or
mutation authority. Existing fixed mutation allowlists remain unchanged.

Initialization validates mechanical conformance only; semantic discovery,
approvals and overall operational readiness remain pending. FW-0012 scaffolding
requires explicit framework and arrangement selection and operator authorization
bound to exact parameters, inventory, framework manifest and target before-state.
There is no migration, update, automatic adoption, network requirement or elevation.
