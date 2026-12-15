# adapt-mcp 0.3.0 and ADAPT-FW-0012

FW-0012 adds explicit standalone/shared-runtime resource arrangements, pinned
framework binding/precedence/integrity, two permitted local omissions and fail-closed
compatibility while preserving governance semantics.

MCP 0.3.0 adds version-aware framework resources, verified shared state/operation
guard execution, explicit opt-in bindings, two bounded read-only resource bundles
and lightweight scaffolding. Existing MCP tool schemas and read-only defaults are
retained. All 140 FW-0011 resources remain byte-identical.

The only new omissions are HUMAN_APPROVAL_GATES.md and supporting_modules/__init__.py.
The other six original omission candidates, all instance-specific authority/state,
evidence, journals, context, workflows and materialized artifacts remain local.

No automatic adoption, migration, update, extra mutation authority, network
dependency, telemetry, elevation or host security change is introduced.
AI-client inference traffic is outside MCP server guarantees. Mechanical
initialization is not whole-instance operational readiness. No cryptographic
Human authentication, universal OS isolation or unmeasured token/cost/speed saving
is claimed. Creation is Windows-qualified, external-layout, empty-target and
operator-authorized, with one binding, per-launch replay and manual interruption
recovery. Organizational deployment approval remains required.

Exact source/package identities, final measured footprints and all validation
results are provided as release assets. Framework publication precedes the
compatible runtime publication; prior releases are preserved.
