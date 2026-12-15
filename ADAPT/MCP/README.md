# ADAPT MCP 0.3.0

Local STDIO runtime for authorized ADAPT instance inspection, version-bound
framework contracts and deterministic scaffold preview. Default launches expose
`adapt_state`, `adapt_capabilities` and `adapt_scaffold_plan`. An explicit
operator-controlled schema-3 launch may additionally expose
`adapt_scaffold_create` for one exact reviewed preview and one attempt.
No additional MCP tools are introduced in 0.3.0.

`adapt_state` retains exactly 21 ordered literal string fields. Observation grants
no execution or mutation authority. The installed `adapt-scaffold` CLI provides
preview, explicit creation and post-creation validation separately from ordinary
read-only MCP launches.

## Framework compatibility

The default remains the unchanged ADAPT-FW-0011 standalone configuration. All 140
issued resource bytes remain unchanged. Existing schema-1 launches and existing
instances do not adopt FW-0012 when the runtime is installed or upgraded.

Explicitly selected ADAPT-FW-0012 supports STANDALONE and SHARED_RUNTIME resource
arrangements. Version, exact resource manifest, capabilities and arrangement are
bound to the saved preview, creation authority and trusted launch configuration.
Shared-runtime scaffolds omit only HUMAN_APPROVAL_GATES.md and the logic-free
supporting_modules/__init__.py. Other local dependencies remain. Missing,
corrupt, unsupported or divergent resources fail closed, without fallback.

Two bounded, allowlisted, read-only contract resource bundles support state
inspection and validation. Canonical templates are distinct from materialized
local artifacts; contracts never supply approvals or discovery findings.

## Installation and operator guides

Use [INSTALLATION.md](INSTALLATION.md) for standard-user installation, upgrade,
uninstall and restoration. Use [RESOURCE_ARRANGEMENTS.md](RESOURCE_ARRANGEMENTS.md)
for exact FW-0012 selection and schema-4 launch binding.

- [SCAFFOLD_CLI.md](SCAFFOLD_CLI.md): explicit parameters, preview and creation.
- [MCP_PREPARATION.md](MCP_PREPARATION.md): read-only discovery and preview.
- [MCP_CREATION.md](MCP_CREATION.md): protected operator authorization and replay.
- [MULTI_INSTANCE.md](MULTI_INSTANCE.md): independent bindings per launch.
- [RELEASE_NOTES_0.3.0.md](RELEASE_NOTES_0.3.0.md): current release scope.

This runtime is released independently as ADAPT-MCP-0.3.0, compatible with the
exact issued FW-0012 identity recorded in the release manifests. Prior 0.1.0,
0.2.0 and FW-0011 release assets and evidence remain historical references.

## Security and limits

Operation is network-independent local STDIO: no application outbound connection,
listener, server-side LLM, remote ADAPT service or telemetry. Installation and
operation require no elevation, AppContainer provisioning, ACL, firewall or
execution-policy changes. SDK network features are not exposed server capabilities.
The AI client's inference traffic is outside MCP server guarantees.

Creation is Windows-qualified, uses external governance layouts and empty or
absent targets, and requires explicit operator authorization. There is one
trusted binding per launch, per-launch replay protection and manual interruption
recovery. Mechanical initialization leaves semantic discovery and approvals
pending. No cryptographic human authentication, whole-instance readiness,
automatic migration or universal OS-enforced isolation is claimed. Organizational
software, security, AI usage and data-handling approval remains required.
