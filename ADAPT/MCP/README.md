# ADAPT MCP 0.2.0

The `0.2.0` runtime exposes three read-only STDIO tools by default:
`adapt_state`, `adapt_capabilities` and `adapt_scaffold_plan`. See
[MCP_PREPARATION.md](MCP_PREPARATION.md) for current schemas, operator-controlled
bindings, limits and examples. The separate operator CLI remains documented in
[SCAFFOLD_CLI.md](SCAFFOLD_CLI.md). An explicitly operator-authorized version 3
launch may additionally expose `adapt_scaffold_create` for one exact reviewed
preview and one attempt. See [MCP_CREATION.md](MCP_CREATION.md) for the operator
procedure, authority boundaries and replay/recovery limits.

For one installation across independent projects, see
[MULTI_INSTANCE.md](MULTI_INSTANCE.md). Use a separate operator-controlled profile
per launch. Pinned FW-0011 path rules retain external governance storage; no
in-project placement or client-controlled switching is added.

Install, upgrade or uninstall using [INSTALLATION.md](INSTALLATION.md). This MCP
package is released independently under `ADAPT-MCP-0.2.0`; pinned framework
ADAPT-FW-0011 and the published MCP 0.1.0 assets remain unchanged. See
[RELEASE_NOTES_0.2.0.md](RELEASE_NOTES_0.2.0.md) and verify release asset hashes.

## Released 0.1.0 reference

The following reference describes the published M01 runtime and its installation
assets. Its version 1 launch configuration and adapt_state contract remain
compatible with 0.2.0. Use the current installation documentation and matching
0.2.0 package assets for the additional capabilities.

One local STDIO capability, `adapt_state`, reads exactly one launch-approved local
fixture instance. Its arguments must be `{}`. The sole successful structured-data
member is `controlPlane`, with the established 21 literal string values in schema
order. Returned state grants no execution or mutation authority.

## Compatibility

Development baseline: ADAPT-FW-0010, commit
`6eb830b138a970f0308bc9ab72be659e4b0ce956`. The additive shared-reader refactor
preserves its existing CLI API. Runtime/package version: `0.1.0`. Tested host:
Windows x64, Python 3.11.4; official MCP Python SDK 2.3.0; installed Codex CLI
0.169.0-alpha.11.1 / extension 26.1111.21308. SDK 2.3.0 supports both the
2026-07-28 and 2025 protocol families; record the actual client-negotiated version
in integration evidence. POSIX handle support is implemented but requires
platform-specific qualification before a supported release claim.

Package availability does not complete Human acceptance or adopt fixes into
existing instances. Release identity and qualification are recorded in the
release asset manifest and acceptance evidence.

The required security model is local STDIO, network-independent application
operation and authorized read-only artifact access under a standard user token.
Normal installation and operation require no administrator privileges,
AppContainer profile, ACL changes, firewall changes or execution-policy changes.
Privileged qualification harnesses are not part of the distribution.

On Windows, the pinned Winloop backend runs in a worker thread, using local IOCP
wakeups. This avoids the standard event loop's temporary loopback TCP listener
for its self-pipe. The main thread retains normal KeyboardInterrupt handling.
There is no network transport or configuration option enabling one.

The original mandatory OS-denial qualification was superseded by the Human
Owner's revised security requirement. Historical AppContainer qualification is
NOT_QUALIFIED / DEFERRED; failed tests remain failures. Optional OS sandboxing
belongs to the deploying organization's security policy. Application checks and
finite runtime observation do not establish a universal OS security boundary.
The connected AI client's inference traffic is outside this MCP server's
network guarantees. Company deployment requires organizational software,
security, AI usage and data-handling approval.

## Install outside the checkout

Use a dedicated local Python 3.11 x64 virtual environment outside the inspected
instance in a user-writable directory. No elevation or AI-client upgrade is
required. Run these commands directly; no unsigned `.ps1` script or execution-
policy change is required. Obtain the wheel, the accompanying
`requirements-runtime-windows-py311.lock`, and the release SHA256 manifest.
Verify those hashes first. In PowerShell, using explicit executable paths:

```powershell
python -m venv 'D:/Tools/adapt-mcp-0.1.0'
& 'D:/Tools/adapt-mcp-0.1.0/Scripts/python.exe' -m pip install --require-hashes -r 'D:/Downloads/requirements-runtime-windows-py311.lock'
& 'D:/Tools/adapt-mcp-0.1.0/Scripts/python.exe' -m pip install --no-deps 'D:/Downloads/adapt_mcp-0.1.0-py3-none-any.whl'
```

For offline installation, supply the matching verified dependency wheelhouse and
add `--no-index --find-links D:/Downloads/wheelhouse` to the dependency command.
Use the supplied lock for tested dependency versions. A bare wheel installation
can otherwise resolve different transitive versions, which are unqualified.

The wheel bundles the exact generic deterministic reader at build time, under
`adapt_mcp.state_reader`; no development checkout imports are needed.

## Explicit trusted launch configuration

Prepare a UTF-8 JSON file outside the inspected fixture, for example
`D:/Tools/adapt-mcp-config/trusted.json`:

```json
{"schemaVersion":1,"instanceRoot":"D:/Disposable/adapt-fixture"}
```

The trusted operator's selection of this configuration explicitly approves that
one root for the launch. Protect the configuration, installation, fixture and
ancestor directories against untrusted edits. Configuration is not OS identity
authentication. Only these two keys are accepted; duplicates, invalid types,
unknown fields, aliases, network/device/drive-relative paths, traversal,
links/junctions/reparse points, hardlinked artifacts and `.git` paths are rejected.
Use a canonical absolute local path. Restart with separately approved
configuration to change targets. Clients cannot select a target.

```powershell
& 'D:/Tools/adapt-mcp-0.1.0/Scripts/adapt-mcp.exe' --config 'D:/Tools/adapt-mcp-config/trusted.json'
```

The fixed artifact is `02_DIRECTOR_LANE/PROJECT_CONTROL_PLANE.md` directly under
the approved instance root. `ADAPT-DEV/ADAPT` would be its conceptual instance
root, but live canonical instances are outside this release's authorized test
scope. Use disposable synthetic fixtures for validation.

## Scoped Codex registration

Pass the MCP server definition as a command-local override. For the installed
Codex CLI, using the same override shape exercised by the native app-server
integration test:

```powershell
$adaptMcp = 'mcp_servers={adapt_m01={command="D:/Tools/adapt-mcp-0.1.0/Scripts/adapt-mcp.exe",args=["--config","D:/Tools/adapt-mcp-config/trusted.json"],enabled=true,startup_timeout_sec=30}}'
codex -c $adaptMcp
```

The tested native integration surface launches `codex app-server --stdio
--strict-config -c $adaptMcp -c analytics.enabled=false -c features.apps=false`
and uses its initialize, ephemeral thread, MCP discovery and tool-call APIs.
The validation override used the test's transparent STDIO proxy around the
packaged runtime. No inference turn or persistent client configuration was
needed. Keep credentials out of these settings. Actual tool discovery and
invocation must be tested; a registration listing alone is insufficient.

## Bounds and security limits

Target input: at most 2,097,152 bytes, measured on the actual opened file and
bounded read. Output: at most 65,536 bytes of
`json.dumps(controlPlane, ensure_ascii=False, separators=(',', ':')).encode('utf-8')`.
The bound applies to the inner 21-field map; the MCP envelope and JSON text
fallback add framing overhead. Public error messages: at most 1,024 UTF-8 bytes;
each stderr diagnostic, including its newline: at most 4,096 UTF-8 bytes.
Oversized state is rejected; values are never truncated. The trusted launch
configuration has a separate 8,192-byte ceiling. Parse failures disclose no raw
document contents or absolute target paths. Unknown launch arguments fail closed.

The runtime opens no network listener, calls no shell or LLM, collects no
credentials and initializes no telemetry. SDK tracing middleware is explicitly
removed; the dependency's telemetry API is present without an exporter/provider.
SDK HTTP/client features are dependencies, not exposed runtime capabilities.
Stdout is reserved for MCP messages; bounded diagnostics use stderr. The runtime
does not write the target, repair/migrate governance, promote sources, execute
actions or maintain a second state database. Dependencies/bytecode must remain
outside inspected roots.

Windows opens and holds ancestor directories without delete sharing, rejects
reparse points, checks the actual launch-approved root identity and final-file
path/attributes, and holds the final read handle without write/delete sharing.
POSIX walks held directory descriptors with `O_NOFOLLOW` and checks root identity
and final-file stability. These are application checks, not an OS sandbox.
A compromised local host, hostile storage, kernel-level aliases, mutable mounts
or uncontrolled ancestor ownership require additional host controls and review.
Concurrent authorized updates can produce a bounded failure; the next call reads
afresh. The runtime does not certify semantic governance correctness.

The shared read-only guard checks only the fixed `.adapt-operations/OWNER.json`
and `HEAD.json` paths, each bounded to 8,192 bytes through the same actual-handle
checks. A prepared or interrupted governed operation blocks state consumption.
The completed-operation epoch must remain unchanged across the Control Plane
read. Missing metadata permits legacy observation; it does not certify that an
older undeclared operation completed. Malformed, linked or unavailable metadata
fails closed. The runtime never creates metadata or performs recovery.

## Build and remove

Build in an isolated disposable checkout with the pinned build requirements in
`pyproject.toml`: `python -m build --no-isolation`. Packaging includes runtime code,
the exact shared reader and read-only operation guard, metadata and generic
documentation/configuration only. Governed writer and recovery engines are
excluded from the MCP package.
It excludes instances, company sources, credentials, maintenance directories,
development evidence and tests. Preserve and verify a package asset inventory
and hashes before distribution.

Stop Codex/server processes using this installation. Remove the scoped profile
entry/file you created. Uninstall with the dedicated environment's
`python -m pip uninstall adapt-mcp`, or remove that dedicated environment after
checking its exact path. Remove the separate launch file if no longer needed.
Do not remove or modify the inspected fixture as part of uninstallation.

Future MCP capabilities, updates, installers, multi-instance management,
automatic governance and full framework externalization are outside this package.

# Deterministic scaffold CLI

The 0.2.0 package adds a separate installed `adapt-scaffold` CLI for
mechanical preview, explicit operator creation and validation. See
[SCAFFOLD_CLI.md](SCAFFOLD_CLI.md) for parameters, pending semantic responsibilities
and safety limits. M02.2 additionally exposes read-only capability discovery and
scaffold preview through MCP.
This package release does not adopt or migrate any existing instance.
