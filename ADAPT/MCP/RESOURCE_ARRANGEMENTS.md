# ADAPT-FW-0012 resource arrangements

Runtime 0.3.0 supports explicit STANDALONE and SHARED_RUNTIME resource arrangements
while preserving all 140 issued FW-0011 resource bytes and its default standalone
scaffold. Framework version, manifest identity and capabilities are selected
explicitly, never inferred from the installed runtime.

The frameworkUse value EXPLICIT_OPERATOR_SELECTION records the operator's
mechanical resource choice. It does not authenticate a person, confer approval or
adopt any existing instance. Creation still requires the exact saved preview,
authorized target before-state and existing per-launch creation controls.

Only SHARED_RUNTIME may omit:
- 15_COMMANDS_AND_DRIVERS/HUMAN_APPROVAL_GATES.md
- TOOLS/supporting_modules/__init__.py

The approval-gates source is obtained from the exact bound installed catalog by
deterministic governing-input reads and bounded AI-facing contract retrieval.
All approval meanings and fixed mutation allowlists are unchanged. Namespace
packaging supports remaining local Python modules without the logic-free initializer.
Reader, operation guard, tooling manifest, schema, STOP rules and mutation matrix
remain local for unextracted consumers. All mutable/authority-bearing records and
materialized outputs remain local.

The local .adapt-framework.json and external trusted schema-4 binding must agree
on frameworkVersion, resourceManifestSha256, resolutionMode, runtimeCapabilities
and frameworkUse. Mode is independent of deployment/routing/initialization.
Missing/corrupt/unsupported dependencies or divergent local sources fail closed;
there is no latest-version or arrangement fallback.

Schema-2/3 preview/creation configurations may specify frameworkSelection with the
same complete record. CLI uses --framework-version ADAPT-FW-0012,
--resource-resolution STANDALONE or SHARED_RUNTIME and
--framework-use EXPLICIT_OPERATOR_SELECTION. Framework identity and arrangement
are included in the complete CLI preview/authorization identity. Default launches
remain read-only. FW-0011 clients/configurations do not adopt FW-0012 on upgrade.

Resource bundles are versioned, exact, read-only and allowlisted. Canonical template
sources are distinct from filled/customized local outputs. Context freshness,
approval, execution, handoff, recovery and mutation requirements are not weakened.
No source-promotion/intake writer is extracted or exposed through MCP.

Use the published framework manifest and runtime provenance to identify exact
versions/commits. Installation/publication alone does not authorize deployment or
adoption. All existing Windows/external-layout/one-binding/empty-target/explicit-
authorization/replay/manual-recovery and organizational approval limits remain.
