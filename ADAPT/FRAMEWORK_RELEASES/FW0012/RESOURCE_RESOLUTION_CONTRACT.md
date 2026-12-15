# FW-0012 Resource Resolution Contract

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
