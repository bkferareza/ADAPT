# MCP preparation tools (M02.2)

Runtime `0.3.0`, released independently of its pinned framework.

The default FW-0011 examples remain compatible. For explicit FW-0012 standalone
or shared-runtime selection and version-bound configuration, use
[RESOURCE_ARRANGEMENTS.md](RESOURCE_ARRANGEMENTS.md). No existing instance is adopted.

This document describes read-only version 1/2 launches. Explicitly authorized
version 3 creation launches are documented in [MCP_CREATION.md](MCP_CREATION.md).
Pinned scaffold resources: ADAPT-FW-0011 at
`e60a08d90b08c6cf232339391c4069a23c91513e`. No dependency changes from M02.1.
Use the matching 0.3.0 wheel in a dedicated standard-user Python 3.11
environment with the existing pinned Windows runtime dependencies. Installation
needs no host security changes. Normal start remains:

```powershell
adapt-mcp --config D:\Requests\trusted.json
```

Exactly three tools are discoverable in read-only launches. All declare readOnlyHint true,
destructiveHint false, idempotentHint true and openWorldHint false.

| Tool | Input | Structured result |
|---|---|---|
| adapt_state | Exactly `{}` | Existing exact 21-string `controlPlane` object |
| adapt_capabilities | Exactly `{}` | Actual runtime/framework version, engine modes/routing/schema, CLI and MCP capabilities, limits and limitations |
| adapt_scaffold_plan | The six required non-path initialization fields below | Validated parameters, framework/template identity, workspace identity, complete file SHA256 inventory/directories, conflicts, pending responsibilities, shared preview hash and canProceed |

Unknown fields, missing arguments and unsupported tool names are refused. No
create, arbitrary read, shell, update, migration, recovery or governance-mutation
tool is registered. Returned data and plan hashes grant no execution authority.

## Trusted binding

The existing configuration remains valid, unchanged:

```json
{"schemaVersion":1,"instanceRoot":"D:\\Governance\\River_ADAPT"}
```

It supports existing state inspection and capability discovery. Scaffold preview
returns a bounded error requiring a version 2 binding. The configuration is not
automatically upgraded and no instance is adopted.

A preview for an absent or empty target uses one operator-controlled binding:

```json
{
  "schemaVersion": 2,
  "scaffoldBinding": {
    "workspace": "D:\\Governance",
    "target": "D:\\Governance\\River_ADAPT",
    "projectDirectory": "D:\\Projects\\River",
    "document": "D:\\Projects\\River\\requirements.md"
  }
}
```

The config file must be outside workspace, target and project roots. Protect the
config and installed runtime with existing host controls. Paths must be explicit,
local, absolute and canonical. The output workspace and project directory must
already exist; the document must exist inside the project. Target must be the
direct child of the authorized output workspace and separate from the project.
Links, junctions, traversal and reparse points are rejected. Only one binding is
accepted; there is no tool argument or automatic mechanism to switch roots.

Workspace/project directory identities are captured at launch and checked before
and after preview. An existing target's identity is also captured. Replacing a
bound directory requires relaunch. A previously absent target may subsequently
appear and be reported as conflicting; it is never silently bound for state
inspection. Relaunch after initialization to bind actual instance state. For an
empty existing target, adapt_state reports the unavailable Control Plane; for an
absent target it returns an error without fabricated state. With an existing
initialized target, version 2 state inspection uses the original M01 reader and
containment/operation guard.

## Shared parameter schema

The engine exports one parameter schema. CLI uses the complete ten-field schema;
MCP removes the four launch-bound path fields. All six remaining properties are
required strings with minLength 1 and maxLength 1024; additionalProperties is
false. DeploymentMode is restricted to MODE_A_EXISTING_SOLUTION or
MODE_B_REQUIREMENTS_ONLY; routingMode to PROTECTED_DEFAULT or DUAL_WRITE. Date
matches YYYY-MM-DD and the engine validates the actual calendar date. Empty,
unresolved, multiline, table-delimiter and otherwise invalid values are rejected
by the shared engine validator. Free-form project type requires justification.

```json
{
  "projectName": "River Monitoring",
  "projectType": "API Service",
  "deploymentMode": "MODE_B_REQUIREMENTS_ONLY",
  "routingMode": "PROTECTED_DEFAULT",
  "date": "2026-12-10",
  "typeJustification": "NONE"
}
```

Neither tool accepts workspace, target, projectDirectory or document as an
argument. The bound paths are combined with validated operator values and passed
to the existing `Scaffold.preview`. Parameter validation, resource discovery,
framework version, conflicts, inventory and preview hash are shared with CLI.

The plan result is a projection of the CLI preview. Its full fileInventory and
directories equal the CLI inventory/directories, and previewIdentity equals
CLI planSha256 for the same parameters and before-state. Internal workspace
snapshots and project input inventories are not exposed. Relevant file/target or
parameter changes change the shared hash. This MCP projection is not a saved CLI
creation plan: explicit CLI creation still requires a fresh full CLI preview.

Example fields, with inventory abbreviated here only:

```json
{
  "frameworkVersion": "ADAPT-FW-0011",
  "workspaceIdentity": {"path": "D:\\Governance", "device": 123, "inode": 456},
  "fileInventory": {"STARTUP.md": "<actual SHA256>"},
  "conflicts": [],
  "pendingResponsibilities": ["Project-document extraction and review; no source truth promoted"],
  "previewIdentity": "<shared CLI planSha256>",
  "canProceed": true,
  "semanticInitialization": "PENDING_HUMAN_OR_AI_REVIEW",
  "mcpScaffoldMutationSupported": false
}
```

Real responses include validated parameters, template identity, all inventory
entries/directories and all pending responsibilities. canProceed concerns
mechanical target readiness only. Nonempty targets return conflicts and false,
without overwriting or repairing anything. Document extraction, semantic MODE_A
discovery, promotion, decisions, approvals and onboarding remain human/AI work.

## Explicit bounds and security limits

| Bound | Value |
|---|---|
| UTF-8 request frame, including newline | 32 KiB |
| Decoded tool-call envelope | 8 KiB UTF-8 |
| Initialization property | 1â€“1024 characters |
| Preview inventory | 512 files |
| Structured result | 128 KiB compact UTF-8 |
| Entire outgoing MCP response frame | 512 KiB UTF-8 |
| Existing adapt_state inner map | Unchanged 64 KiB |
| Shared engine workspace inventory | 10,000 entries; 16 MiB/file; 64 MiB total |
| Full CLI preview | Unchanged 2 MiB |

Frames exceeding the pre-parse bound terminate the STDIO session with a static
bounded diagnostic; relaunch with a valid request. Other invalid calls return
bounded errors without raw paths/project text. Inventories/results are rejected
rather than truncated into incomplete successful previews. Structured data and
its text representation are bounded; the original state input/error limits and
actual-handle containment remain intact.

The SDK's explicit stdin adapter bounds allocation before JSON parsing. The
existing Windows worker-thread Winloop/IOCP backend and disabled tracing remain
in use. Tools require no elevation and perform no creation, subprocess execution,
network calls, telemetry, ACL/firewall/AppContainer or execution-policy changes.
The operator CLI is the separate creation path; MCP never calls `Scaffold.create`.

These are application-level controls and finite observed security properties,
not universal network isolation or an OS sandbox. Connected AI-client inference
traffic is outside MCP guarantees. Organizations retain software/security/AI/data
approval responsibilities. Windows is the qualified environment for this slice;
semantic completeness, automatic recovery and simultaneous multiple targets are
outside its scope. No release publication or existing-instance adoption occurs.
