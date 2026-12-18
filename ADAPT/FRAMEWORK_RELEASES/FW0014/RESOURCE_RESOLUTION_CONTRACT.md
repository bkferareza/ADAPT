# ADAPT-FW-0014 release applicability

Only explicitly selected STANDALONE installations are supported in this image.
Use the complete local tooling and approval gates with the exact SHA256 of this
image's RESOURCE_MANIFEST.json. No MCP installation is required. Any shared
instructions or qualification below are retained FW-0012 history only.
Existing roots require separate assessment and approval. See FW0014.md for reviewed new-target recovery and legacy limits. FW0013.md is historical only.

# Historical FW-0012 Resource Resolution Contract

Status: FW-0012 release contract. Issuance is verified through ADAPT-FW-0012. No existing-instance adoption implied.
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
approvals and overall operational readiness remain pending. Version-selected scaffolding
requires explicit framework and arrangement selection and operator authorization
bound to exact parameters, inventory, framework manifest and target before-state.
There is no migration, update, automatic adoption, network requirement or elevation.

## Compatibility limits on existing installations

Existing target: STOP initialization. Apply the SCAFFOLD_OUTPUT_CONTRACT.md
Target decision table. Within separate read authority, distinguish distribution
verification, ordinary state consistency, recovery admission and upgrade feasibility.
Preserve an FW-0011 installation on its own issued basis. Never infer selection.

* FLC-016. The issued FW-0012 verifier cannot admit the shared initializer
  omission. Preserve that refusal on unpatched installations. Only a separately
  approved installation of the prospective correction may use the admission
  rules below. Do not backfill either omitted file, discard evidence or switch
  arrangements to obtain admission.
* FLC-017 (historical FW-0012 limitation, superseded for the approved standalone route). framework_transition expects a verified materialized
  issued source and complete installation. A distribution checkout alone is
  insufficient. Its reviewed replacements cannot attest adding .adapt-framework.json,
  removing local payload, or changing 10_CONTEXT_ECONOMY/CONTEXT_RULES.md outside
  the allowed families. Refuse unsupported transitions. Preserve customizations,
  backup, approval, history and ledger. Route to Maintainer compatibility review.
  No automatic adoption, migration, backport, ledger rewrite or retry.

These limits apply to the affected operation. An independent operation requires
its own valid authority, scope, dependencies, current evidence and ordinary guards.

## Historical FLC-016 prospective maintenance admission

This rule does not change initialization or authorize adoption. Before running
installed code, verify its source, approval, root, manifest and installation
against independently retained deployment evidence. Never construct approval
or a trusted baseline by hashing an unverified target.

The existing host installation record must carry framework_binding matching
the independently authorized version, manifest SHA256, explicit operator use,
arrangement and canonical sorted runtime capabilities. Bind the exact local
.adapt-framework.json bytes in installed_hashes. Retain all six governing
contract hashes, the tooling manifest and the approved local payload. Preserve
the complete distribution source manifest in both arrangements.

* STANDALONE requires the local initializer and local HUMAN_APPROVAL_GATES.md
  with its exact installed hash. The canonical gate text permits LF or CRLF.
  No shared reader or MCP installation is required.
* SHARED_RUNTIME requires the two declared omissions. Exclude only those two
  from the standalone local hash set. Verify the approval gates through the
  pinned runtime on every admission and live recheck. Neither a local duplicate
  nor an unavailable runtime permits fallback. Check every other required path.

A missing external record requires a deployment owner review. A binding,
capability, gate or inventory mismatch requires compatibility review against
the approved installation. A changed dependency invalidates review. Preserve
an interrupted claim and escalate without resume. Never repair an unknown
obligation or relax human capacities. Each structural action and recovery
context action requires its own exact approval, audit and STOP. A validated
recovery pack stays archived. Blocker resolution, handback and ordinary
authority remain separate. Historical audit alone grants no admission.
