# ADAPT MCP 0.3.0 installation and operation

MCP 0.3.0 supports unchanged ADAPT-FW-0011 standalone instances and explicit
ADAPT-FW-0012 STANDALONE/SHARED_RUNTIME arrangements. Installing or upgrading the
runtime does not adopt, migrate or change any existing instance.

Install the published wheel in a standard-user Python 3.11+ virtual environment.
Use the published SHA256SUMS, compatibility/dependency inventories and exact
requirements lock. An offline wheelhouse is supported; runtime operation itself
has no network or remote-service dependency. Do not install dependencies inside
an inspected instance.

    python -m venv <authorized-runtime-environment>
    <environment-python> -m pip install <verified-adapt_mcp-0.3.0-wheel>

For offline installation, provision all hash-locked dependencies through approved
organizational channels, then install with --no-index/--require-hashes and install
the verified runtime wheel with --no-deps. No administrator rights, AppContainer,
ACL, firewall or execution-policy changes are required.

Existing schema-1 launch configuration stays valid for FW-0011:
{"schemaVersion":1,"instanceRoot":"<absolute-authorized-instance>"}
The trusted JSON file must be outside all inspected/bound roots.

New FW-0012 scaffolding is explicit:
    adapt-scaffold preview --parameters <absolute-json> --framework-version ADAPT-FW-0012 --resource-resolution STANDALONE --framework-use EXPLICIT_OPERATOR_SELECTION
Select SHARED_RUNTIME instead only when the pinned installed runtime is required.
Use the existing create/validate commands and exact saved CLI preview. Default CLI
selection remains unchanged FW-0011 STANDALONE. Deployment/routing/initialization
modes are separate from resource arrangement.

For MCP preview, schema 2 binds the authorized workspace/project/document/target.
For one operator-authorized creation attempt, schema 3 additionally binds the full
saved CLI preview artifact and previewIdentity. FW-0012 selection is recorded in
frameworkSelection using the exact framework/version/manifest/capabilities/mode/
frameworkUse record from that preview. MCP arguments cannot choose authority,
replacement roots, framework versions or arrangements.

Both FW-0012 arrangements generate .adapt-framework.json. It is resource metadata,
not a second Control Plane or an approval. For state inspection, schema 4 contains
instanceRoot and frameworkBinding equal to that local record. The installed
runtime verifies the exact manifest and capabilities. A mismatch, corrupt resource,
unsupported version or missing shared-runtime dependency causes STOP, never fallback.

FW-0012 SHARED_RUNTIME omits exactly HUMAN_APPROVAL_GATES.md and the logic-free
supporting_modules/__init__.py. Other six omission candidates remain local.
STANDALONE retains all files and ordinary local operation without MCP installed.
The shared runtime exposes the exact state-inspection/bounded-validation resources
at adapt-framework://contracts/ADAPT-FW-0012/. Framework contracts/form sources are
references, never approvals, evidence or materialized project outputs.

Upgrade from published 0.2.0 changes only the installation. Existing FW-0011
configuration and instance bytes are preserved; default framework selection stays
FW-0011. Experimental 0.3.0.dev* instances are not automatically migrated to the
final FW-0012 identity. No candidate hash or disposable-use marker is treated as a
final release binding.

Uninstall adapt-mcp from its environment using pip. Instance/configuration files
remain in their authorized locations. SHARED_RUNTIME consumers must fail while
the dependency is absent; restoring the exact compatible 0.3.0 distribution and
framework identity restores inspection without modifying instance data. There is
no auto-update, migration, automatic fallback or recovery.

Creation is Windows-qualified and supports external governance layouts with empty
or absent direct-child targets. There is one trusted binding per launch, read-only
defaults, explicit operator authorization, per-launch replay protection and manual
recovery after interrupted creation. Mechanical initialization does not establish
semantic discovery, approvals or whole-instance operational readiness.

No cryptographic Human authentication or universal OS-enforced isolation is
claimed. MCP is local STDIO, network-independent and has no telemetry or server-side
LLM service. The connected AI client's inference traffic is outside these server
guarantees. Organizational software/security/AI/data-handling approval remains
required. See RESOURCE_ARRANGEMENTS.md and release compatibility/provenance assets
for exact identities and supported operations.
