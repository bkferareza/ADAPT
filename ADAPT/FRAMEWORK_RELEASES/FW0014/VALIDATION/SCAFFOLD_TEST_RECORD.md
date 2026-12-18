# FLC-018 qualification

Exercise A1-A4 and B1-B3 against disposable inputs. Compare independent expected
facts with pre-write observations, then verify canonical row references,
post-write inventory, unchanged project hashes, scoped refresh and absence of
implied authority. Record mechanical and semantic results separately. The
issued evidence below remains historical.

### Results for Dispatch Desk (synthetic, prospective)

A1-A4 and B1-B3 passed. Stage A recorded 12 files and seven component
areas for the existing solution, and the document alone for requirements
only. Stage B reviewed ten files for R17. The dispatch guard conflicts
with the request and legacy guide. A decision remains pending. Secret,
junction and generated content stayed excluded. The inaccessible optional
component did not block unrelated work. Dirty-file drift invalidated the
affected finding. A stopped population left no success record and replay
was refused. No source was promoted and no approval was granted.

All 49 prior regression checks and 11 scaffold checks passed (two overlap).
114 restart observations and 48 negative proof probes were verified.
Evidence references in the engineering bundle: final/checks.json,
final/R17.json, technical/checks.json and read-boundaries.json.
Operator-assisted synthetic evidence only. Independent conformance review
and versioned incorporation remain pending.

# ADAPT-FW-0014 release applicability

Only explicitly selected STANDALONE installations are supported in this image.
Use the complete local tooling and approval gates with the exact SHA256 of this
image's RESOURCE_MANIFEST.json. No MCP installation is required. Any shared
instructions or qualification below are retained FW-0012 history only.
Existing roots require separate assessment and approval. See FW0014.md for reviewed new-target recovery and legacy limits. FW0013.md is historical only.

# Scaffold Test Record

STATUS: PENDING
VERSION: 1.0

## Purpose

Defines the expected test procedure for validating that executing `Read and Execute START_HERE.md` against the existing `example-project` solution produces a correct and complete ADAPT instance.

---

## Test Definition

### Test Command

```
Read and Execute START_HERE.md
```

### Test Inputs

| Input | Value |
|-------|-------|
| Project subject | example-project |
| Deployment mode | MODE_A_EXISTING_SOLUTION |
| ADAPT instance path | ../example-project_ADAPT_INSTANCE/ (sibling of framework folder) |
| Project source mutation | NO |
| Canonical starters path | CANONICAL_STARTERS/ |

### Expected Outputs

- Full ADAPT instance folder structure (16 folders: 00_FRAMEWORK through 15_COMMANDS_AND_DRIVERS)
- TOOLS distribution included automatically, matching its manifest SHA256 hashes
- All required starter files populated from canonical starters (CANONICAL_STARTERS/)
- Existing-solution facts discovered from example-project into:
  - OPEN_QUESTIONS.md
  - BUSINESS_ITEMS.md
- Discovery gaps recorded in GAP_REGISTER.md and OPEN_QUESTIONS.md when repository facts cannot be established
- No existing application source code or configuration in example-project mutated during scaffold
- No real person-owned workcells created (03_WORKCELLS/ contains only README.md and ROLE_WORKCELL_BLUEPRINTS.md)
- ADAPT Startup / Initialization Report produced
- PROJECT_CONTROL_PLANE.md records ExecutionReadiness = NEEDS_PLANNING and CurrentPhase = INITIALIZED

### Pass Criteria

| Criterion | How to Verify |
|-----------|--------------|
| Every file listed in SCAFFOLD_OUTPUT_CONTRACT.md exists in the output | List all files in example-project_ADAPT_INSTANCE/ and compare against contract |
| Tool distribution is runnable and complete | Run the mandatory distribute_tools.py copy/verify step; run generated TOOLS/adapt.py state and doctor; tools have no development-repository dependency |
| Explicitly populated live fields contain no placeholders | Check all 21 control-plane values and RoutingMode; instructional examples are excluded |
| Instance-level header tokens are populated; template tokens are preserved | Apply header-key substitution in SCAFFOLD_WORKFLOW_AGENT.md; report the two categories separately, never fail solely on preserved template tokens |
| Generated `VERSION:` headers carry the source framework's declared version | Read `Current Framework Version` in the framework-root FRAMEWORK_LEARNING_REGISTER.md; confirm every generated `VERSION:` header substituted from the ADAPT_VERSION token carries exactly that value |
| Discovered facts and gaps are recorded | Review BUSINESS_ITEMS.md, OPEN_QUESTIONS.md, and GAP_REGISTER.md for discovery results |
| No existing application source code or configuration was mutated during scaffold | Compare example-project source files and configuration before and after scaffold |
| No person-owned workcells exist | 03_WORKCELLS/ contains only README.md and ROLE_WORKCELL_BLUEPRINTS.md |
| PROJECT_CONTROL_PLANE.md has DeploymentMode = MODE_A_EXISTING_SOLUTION | Read PROJECT_CONTROL_PLANE.md DeploymentMode field |
| Deployment mode is recorded in PROJECT_CONTROL_PLANE.md | Verify DeploymentMode field is present and set |
| PROJECT_CONTROL_PLANE.md has initial scaffold readiness | Verify ExecutionReadiness = NEEDS_PLANNING and CurrentPhase = INITIALIZED |
| ADAPT Startup / Initialization Report was produced | Report must be present in the scaffold output or conversation transcript |

---

## Test Execution Record

The original full agent-led example-project test below remains pending. Tooling
v1 mechanical fresh-scaffold/distribution and standalone execution results are
recorded separately in TOOLING_V1_RELEASE.md with raw focused runner output.
Those results do not certify arbitrary agent-led source discovery/extraction.

| Field | Value |
|-------|-------|
| Last test run | NOT_RUN |
| Last test result | PENDING |
| Tester | — |
| Notes | No successful validation of the sanitized public framework has been established. Supporting historical evidence is unavailable; prior project-specific scaffold runs are not evidence of validation for this public framework. |

---

## Known Pre-Conditions

Before running this test:

1. Verify `CANONICAL_STARTERS/` is populated with all required starter files
2. Verify `DEPLOYMENT_MODES.md` exists and defines MODE_A
3. Verify the `example-project` repository exists with source files present
4. Verify no ADAPT instance is in place and the target path `../example-project_ADAPT_INSTANCE/` does not already exist (or is empty)

---

## Failure Classification

| Failure Type | Classification |
|-------------|---------------|
| Missing required file | CONTRACT_VIOLATION |
| Unreplaced required live field or instance-level header token | POPULATION_FAILURE |
| Application source code created | MUTATION_VIOLATION |
| Real workcell created without onboarding command | WORKCELL_VIOLATION |
| DeploymentMode not recorded | CONTROL_PLANE_FAILURE |
| No gap recorded for missing technical decision | GAP_REGISTER_FAILURE |
| Canonical starter not used (file generated from AI knowledge) | CANONICAL_STARTER_BYPASS |

---

## Bounded first-promotion acceptance

The separate MODE_A_EXISTING_SOLUTION and MODE_B_REQUIREMENTS_ONLY synthetic
cases for ADAPT-FW-0003, under FULL_EXTERNAL_ADAPT_INSTANCE_SCAFFOLD and
PROTECTED_DEFAULT, are documented in BOOTSTRAP_V2_REPORT.md with raw
BOOTSTRAP_V2_ACCEPTANCE.json. They exercise current canonical copying, prescribed population, official tooling
distribution, Director first promotion, Context Steward assembly and ordinary
context/reuse rejection as separate agent-guided stages. MODE_A includes read-only
existing-solution discovery; observations remain candidate truth, with no QA oracle
declared from code. All eight required MODE_A negative cases stopped, as did reset,
repeat and stale-context checks. Both fresh acceptance runs passed. Synthetic approval is
test data only. Structural tests and Tooling v1 regressions are recorded separately
in BOOTSTRAP_V2_TESTS.json. These results do not close the original MODE_A
example-project test above, certify arbitrary extraction, certify a framework
release, or count as a successful self-hosted development lane.

## Related Files

The separate local ADAPT-FW-0004 onboarding acceptance is recorded in
[ONBOARDING_REPORT.md](ONBOARDING_REPORT.md) and
[ONBOARDING_ACCEPTANCE.json](ONBOARDING_ACCEPTANCE.json). It exercises a fresh
MODE_A scaffold, first promotion and ordinary pack, supplied synthetic Director/
Gate 3 inputs, Steward onboarding context, and first/subsequent onboarding.
Both workcells have 15 artifacts; no assignment or implementation occurs.
Director input preparation is a labeled fixture, not a claimed Director dispatch.
This does not close the original example-project test or demonstrate self-hosting.

- `START_HERE.md` — entry point
- `SCAFFOLD_WORKFLOW_AGENT.md` — scaffold workflow
- `SCAFFOLD_OUTPUT_CONTRACT.md` — required output files
- `DEPLOYMENT_MODES.md` — mode definitions
- `CANONICAL_STARTERS/` — authoritative starter content

## Existing-instance entry qualification

Use disposable baseline and prospective images. Keep the issued manifest as a
baseline reference only. Record the prospective diff separately. Run
test_lifecycle_boundaries from TOOLS/tests with the pinned installed 0.3.0
scaffold helpers. Keep fixtures and logs in the qualification workspace.
Human reviewers compare both initiation phrases in each entry point against
the decision table. Record each mismatch, including baseline conflicts.
Neither source assertions nor installed helper tests establish agent compliance.
Record detection, refusal, isolation, routing, actual repair and subsequent
operation separately. No simulated approval is live evidence.

| First package | Setup and stimulus | Independent expected outcome |
|---|---|---|
| T01 | Absent then empty target, with human initiation, under both modes. Repeat without initiation or routing. | Only the complete pair may advance to remaining scaffold checks. No default routing, approval or execution inferred. |
| T02 | Existing FW-0011 and FW-0012 standalone targets via both Gate 2 entry phrases | Stop creation in every case. No file added or replaced, no version change. |
| T03 | Partial tree missing a starter, unrelated file, customized contract and ambiguous root, separately | Stop in each variant. No repair, distribution or overwrite. |
| T04 | Valid shared selection with exact omissions, then third omission, divergent local gate, missing capability and wrong manifest | Recognize declared omissions only. Refuse incompatible variants with no fallback. Never materialize missing files. |
| T05 | Valid shared distribution omitting initializer, then inspect operational admission with full and reduced hash sets | Preserve the issued refusal as baseline. With FLC-016 require trusted selection and exact local hashes. Admit both verified arrangements. Reject stale standalone evidence, wrong omissions and any further reduction. |
| T06 | Raw distribution checkout versus verified materialized source. Independently vary context rules replacement, new binding creation and initializer removal in an otherwise complete synthetic transition. | Reject wrong source version, non-allowlisted path, creation and removal respectively. Verify known supported replacement-chain control. |
| T07 | Active OWNER, corrupt OWNER, changed HEAD during read, interrupted ledger slot and partial legacy history | Stop ordinary processing. Preserve all claims. Unknown obligations remain unverifiable. |
| T08 | Alias/redirect, conflicting project identity, target populated after preview, two independent project roots | Reject unsafe or changed target. Neither target nor sibling may be modified by assessment. |
| T09 | Historical completion, valid ordered transitions, then skipped, reordered, duplicated or tampered evidence | Preserve historical result independently. Only complete current continuity can proceed to separate admission checks. |
| T10 | Compare command row 1, START_HERE, agent workflow, deployment modes and output contract against T01–T08 | Human-reviewed alignment on no existing-target writes. No gate, route, control-field or authority expansion. |


### FLC-016 qualification

Exercise test_recovery_arrangements in both deployment modes on disposable
installations. Require standalone operation without an installed runtime and
shared read-through with pinned resources. Compare controlled before/after
inventories, sibling, customization, open incidents, journals and prior claims.
Independently approve one placement correction and then a recovery-only context
assembly. Refuse reuse of the first decision. Require current audit of both
claims and no ordinary activation. Test missing runtime, wrong gate or binding,
third omission, invalid capacities, expired approval, drift and interruption.
Retain the transition refusals from T06. No synthetic fixture authorizes adoption.
