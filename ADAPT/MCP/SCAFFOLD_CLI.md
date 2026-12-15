# Installed deterministic scaffold foundation (M02.1)

Runtime: `adapt-mcp 0.3.0`.

The default FW-0011 examples remain compatible. For explicit FW-0012 standalone
or shared-runtime selection and version-bound configuration, use
[RESOURCE_ARRANGEMENTS.md](RESOURCE_ARRANGEMENTS.md). No existing instance is adopted.

Pinned canonical framework: ADAPT-FW-0011, published commit
`e60a08d90b08c6cf232339391c4069a23c91513e`.
This package is released independently of the framework. No existing instance is adopted or migrated.

The synchronous `adapt-scaffold` CLI is separate from the STDIO MCP server.
Read-only MCP launches expose state, capabilities and scaffold planning. Version 3
launches may separately authorize one exact creation attempt; see MCP_CREATION.md.

## Explicit input

Place this JSON outside the authorized output workspace, and replace all paths
and project values with actual operator inputs. The project directory and its
document must already exist; the document is read and hashed, not interpreted.

```json
{
  "workspace": "D:\\Projects\\Governance",
  "target": "D:\\Projects\\Governance\\River_ADAPT",
  "projectDirectory": "D:\\Projects\\River",
  "document": "D:\\Projects\\River\\requirements.md",
  "projectName": "River Monitoring",
  "projectType": "API Service",
  "deploymentMode": "MODE_B_REQUIREMENTS_ONLY",
  "routingMode": "PROTECTED_DEFAULT",
  "date": "2026-12-10",
  "typeJustification": "NONE"
}
```

All keys are required. No routing, date, project identity or deployment mode is
invented. ProjectType uses canonical classifications; other values require an
explicit non-NONE justification. Values cannot contain Markdown table delimiters,
newlines, NUL or unresolved `{{...}}` placeholders.

`workspace` explicitly authorizes a local existing output parent. `target` names
the inner ADAPT directory, must be a direct child of that workspace, and must be
absent or empty. Unrelated workspace files are retained. Unrelated files within
the target cause a conflict. The project and instance must be separate, matching
the canonical external-instance placement rule. Paths must be absolute and
canonical. UNC paths, traversal, links, junctions and reparse points are refused.

Both existing deployment modes are supported:

- MODE_B_REQUIREMENTS_ONLY: the project has only the specified input document
  (Git metadata does not count as application source).
- MODE_A_EXISTING_SOLUTION: additional source/configuration/documentation files
  are present. Read-only path/hash observations precede artifact creation.
  Semantic discovery remains pending.

Both existing routing choices PROTECTED_DEFAULT and DUAL_WRITE are supported.

## Operator commands

Save inputs and preview outside `workspace`: saving a preview inside it changes
the target before-state and correctly invalidates that preview.

```powershell
adapt-scaffold preview --parameters D:\Requests\river.json > D:\Requests\river.preview.json
adapt-scaffold create --parameters D:\Requests\river.json --preview D:\Requests\river.preview.json
adapt-scaffold validate --parameters D:\Requests\river.json
```

Preview reads only and reports resolved parameters, framework/template identity,
exact file SHA256 inventory, directories, conflicts and canProceed. Creating
requires the saved preview and the same parameters, project input hashes,
template identities and entire authorized-workspace before-state. A changed
binding requires a new preview. The hash is an integrity binding, not a signature,
approval token or authentication of a human. An operator's direct CLI creation
invocation supplies the explicit creation instruction for this slice.

Exit 0 means the requested mechanical command succeeded. It does not mean that
source truth was accepted, human identity was authenticated, semantic discovery
was completed or execution is ready. Exit 1 reports bounded failure JSON on
stderr; argparse usage errors use exit 2.

## Deterministic and pending responsibilities

The engine copies all canonical starters, creates the existing inventory's
directories, applies only contracted instance header substitutions, populates
all 21 control-plane fields, binds RoutingMode in the scope guardrail and copies
the existing manifest-listed tooling/recovery payload. The two canonical
placeholder-example files are excluded from substitution. Future record and
template placeholders remain intact. No requirements, source promotion, approval,
Director identity or workcell assignment is fabricated.

The startup report records MECHANICAL_SCAFFOLD_COMPLETE_SEMANTIC_INITIALIZATION_PENDING,
input hashes, template provenance and pending responsibilities. An OPEN OQ-001
and GAP-T11-001 record that project-document extraction and semantic discovery
review are unfinished. SourceTruthVersion remains NONE, ExecutionReadiness
NEEDS_PLANNING, CurrentPhase INITIALIZED and the next command Run Director intake.
Project-specific truth extraction, technical decisions, source acceptance and
Director designation require human/AI judgment under the existing contracts.
This is deterministic mechanical scaffolding, not a claim of fully AI-assisted
initialization completion. Mode detection checks file presence, not language or
framework semantics; it does not execute project code.

Equivalent parameters and input bytes yield identical artifacts. STARTUP.md also
binds exact instance/workspace/project/document paths; those are the documented
instance-specific differences between separate targets. The explicitly supplied
date and project identity are also reflected in contracted instance headers.

## Interruption and security boundaries

Creation uses exclusive file creation and Windows directory handles that prohibit
ancestor rename. It retains `.adapt-operations/OWNER.json` until generation,
validation and unrelated-workspace preservation checks pass. The existing M01
operation guard refuses this incomplete state. The initialization owner is not
one of the typed promotion/intake recovery operations and grants no recovery
authority. Failures retain partial files and the saved external preview. Creation
and validation fail closed; no automatic rollback, deletion, resume or repair is
offered. Inspect and preserve evidence before any separately authorized bounded
manual recovery. A successful instance retains an empty `.adapt-operations`
directory, compatible with the existing unmanaged M01 epoch.

No new transaction subsystem, ACL changes, elevation, firewall changes,
AppContainer provisioning, execution-policy changes, network calls, telemetry or
project-code execution are required. Local file fsync and held handles do not
claim atomic multi-file commits or power-loss durability. Cooperative processes
and existing host controls remain part of the deployment environment; this is
not an OS security sandbox. Connected AI-client inference traffic is outside the
MCP server's network guarantees. Organizational software/security/AI/data approval
still applies to company deployment.

Creation is qualified on Windows only in M02.1. Read inventories are bounded to
10,000 entries, 16 MiB per file, 64 MiB total and a 2 MiB saved preview. Use a
narrower output parent for larger workspaces. Packaged canonical resources are
hash-checked and pinned to FW-0011; missing/incompatible resources fail closed.
Hashes bind installed resources but do not authenticate a publisher. Validation
checks the exact generated artifact set, hashes, canonical contracts and existing
tool-distribution verifier. It uses the saved input observation to check the
scaffold; it does not claim semantic correctness or continued project immutability.
