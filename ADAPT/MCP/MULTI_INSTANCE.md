# One installation, independent projects (M02.4)

Runtime **0.3.0**; canonical resources pinned to

The default FW-0011 examples remain compatible. For explicit FW-0012 standalone
or shared-runtime selection and version-bound configuration, use
[RESOURCE_ARRANGEMENTS.md](RESOURCE_ARRANGEMENTS.md). No existing instance is adopted.

ADAPT-FW-0011. One installed runtime can serve multiple projects through separate
operator-controlled launch profiles, with one target per launch. No new MCP tool,
workspace discovery, dynamic switching or second approval mechanism is added.

## Supported placement

Use an absent or empty instance directory **outside** the application project.
Existing application files and Git repositories are supported in MODE_A. A
document-only project uses MODE_B. Both canonical routing choices remain
available, supplied explicitly. Separate/sibling governance directories remain
supported; existing application source and Git metadata are read-only inputs.

```text
D:/Work/Aster/                         existing application repository
D:/Governance/Aster_ADAPT/             dedicated empty/absent target
D:/Profiles/Aster/                    operator parameters, previews and configs

D:/Work/Boreal/                        independent document-only project
D:/OtherGovernance/Boreal_ADAPT/       another external governance target
D:/Profiles/Boreal/                   separate operator profile
```

Target must be a direct child of its explicitly authorized existing workspace
(D:/Governance or D:/OtherGovernance here). A nonempty workspace is permitted;
unrelated workspace files are preserved. The actual target must be empty/absent.
No .gitignore, Git configuration, build/project configuration or application
source is automatically changed. Git metadata may never be a target.

Co-location under an application repository is **not enabled** in the pinned
framework. START_HERE.md, ADAPT Instance Path, and SCAFFOLD_WORKFLOW_AGENT.md,
ADAPT Instance Path, both say: `Do not create the ADAPT instance inside
PROJECT_FOLDER.` A later Valid Stop Conditions clause refers to paths inside
the project without an explicit user-provided path, and the output contract says
outside by default. These do not establish an unambiguous exception to both
explicit prohibitions. The existing restriction is retained; canonical semantics
were not changed. An existing repository can still use its own external instance.

## Install once

Create a dedicated standard-user Python 3.11 environment and install the existing
hash-locked runtime dependencies plus the matching release wheel. For an
offline installation, use the approved runtime wheelhouse:

```powershell
python -m venv D:\Tools\adapt-mcp
& D:\Tools\adapt-mcp\Scripts\python.exe -m pip install --no-index --find-links D:\Downloads\wheelhouse --require-hashes -r D:\Downloads\requirements-runtime-windows-py311.lock
& D:\Tools\adapt-mcp\Scripts\python.exe -m pip install --no-index --no-deps D:\Downloads\adapt_mcp-0.3.0-py3-none-any.whl
```

Use these same executables for every project; do not reinstall per profile. No
elevation or host security configuration changes are needed. Protect installed
code and operator profiles using existing host controls.

## Prepare one explicit profile

Save all ten CLI parameters outside every bound root. See SCAFFOLD_CLI.md for the
full schema. Example paths:

```json
{
  "workspace": "D:\\Governance",
  "target": "D:\\Governance\\Aster_ADAPT",
  "projectDirectory": "D:\\Work\\Aster",
  "document": "D:\\Work\\Aster\\requirements.md",
  "projectName": "Aster",
  "projectType": "API Service",
  "deploymentMode": "MODE_A_EXISTING_SOLUTION",
  "routingMode": "PROTECTED_DEFAULT",
  "date": "2026-12-10",
  "typeJustification": "NONE"
}
```

Prepare a version 2 read-only preview profile with the same four path values in
scaffoldBinding, as documented in MCP_PREPARATION.md. Its schemaVersion is 2;
it contains no creationAuthorization. The configuration must be outside all bound
roots. It can preview an uninitialized target but cannot invent state or create.

## Register with Codex, discover and preview

Use a command-local MCP configuration selecting the explicit profile:

```powershell
codex -c 'mcp_servers={adapt={command="D:/Tools/adapt-mcp/Scripts/adapt-mcp.exe",args=["--config","D:/Profiles/Aster/preview.json"],enabled=true,startup_timeout_sec=30}}'
```

Discover the tools, invoke adapt_capabilities with `{}`, then call
adapt_scaffold_plan with the six non-path initialization values. Paths are
operator-bound and cannot be supplied or switched through tool arguments. All
three tools in this launch are read-only.

## Review, authorize and create

Generate the full CLI preview with the same installation:

```powershell
& D:\Tools\adapt-mcp\Scripts\adapt-scaffold.exe preview --parameters D:\Profiles\Aster\parameters.json > D:\Profiles\Aster\full-preview.json
```

Review that actual full preview and its planSha256. Use the **existing version 3
procedure in MCP_CREATION.md** to prepare create.json: the same scaffoldBinding,
operation SCAFFOLD_CREATE, the full previewFile and exact previewIdentity. This is
the same authorization model, not another approval mechanism. The MCP projection
is not a full CLI creation plan.

Stop the preview launch and deliberately start Codex with the same installed
command and D:/Profiles/Aster/create.json. The fourth tool is now discoverable.
Call adapt_scaffold_create with only the reviewed previewIdentity. Success means
actual shared-engine creation and validation completed. The launch has one
attempt, including preflight failure; no automatic retries are allowed.

Validate independently with the CLI if desired:

```powershell
& D:\Tools\adapt-mcp\Scripts\adapt-scaffold.exe validate --parameters D:\Profiles\Aster\parameters.json
```

## Relaunch for read-only work; use the next project

Stop/disable the creation-enabled launch after the attempt. For ordinary state
inspection use the minimal existing configuration:

```json
{"schemaVersion":1,"instanceRoot":"D:\\Governance\\Aster_ADAPT"}
```

Start the same executable with this read-only configuration; adapt_state reads
the actual initialized Control Plane. Do not assume a target absent at the old
launch was silently adopted.

For Boreal or another project, prepare that project's explicit parameters and
profiles, stop the previous profile as appropriate and select the other config
path in the same Codex command. No reinstall, global registry, discovery scan or
client-driven root change occurs. Do not copy another project's authorization:
paths, parameter/template identities, preview SHA256 and before-state are bound
to exactly one instance and mismatches fail closed.

## Limits retained

Default launches are read-only. Creation is Windows-qualified and requires one
explicitly authorized empty/absent external target. Existing request/inventory/
response limits apply. Links, junctions, path aliases, traversal, Git metadata,
existing-instance overwrite and conflicting bindings are refused. No application
files, .gitignore or Git/build configuration are modified by the runtime.

Per-launch replay protection is not durable across restarts or processes. Fresh
operator review is required before another attempt. Configuration files and
same-user processes do not authenticate a human; use direct operator CLI creation
if the trusted configuration cannot be kept independent of the MCP caller.
Interrupted/uncertain creation retains evidence for separately scoped manual
recovery; no automatic rollback, repair or migration is offered.

Semantic discovery/extraction, source promotion, onboarding and ordinary governed
execution remain outside this slice. No runtime network dependency, telemetry,
host security changes, universal isolation or OS security boundary is introduced.
AI-client inference traffic remains outside MCP guarantees. Organizational
software/security/AI/data approval still governs company deployment. This is an
separate MCP package release, not a framework release or instance adoption.
