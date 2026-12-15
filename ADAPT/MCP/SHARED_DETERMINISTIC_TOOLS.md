# Shared deterministic tools (M03.2)

This document retains the corresponding M03 slice design rationale. Current
release selection, arrangements and operator procedures are defined in
[RESOURCE_ARRANGEMENTS.md](RESOURCE_ARRANGEMENTS.md) and [INSTALLATION.md](INSTALLATION.md).

Runtime: 0.3.0. Pinned framework: ADAPT-FW-0011.

The installed runtime already supplied exact build-time copies of the canonical
state_reader.py and operation_guard.py in MCP 0.2.0 and M03.1. M03.2 retains those
implementations, adds explicit version-bound integrity and compatibility checks,
and removes the development-checkout import fallback from the MCP parser path.
It does not extract a second implementation or automatically adopt a new instance
layout. No existing instance file is replaced or removed.

## Provider and dependencies

The internal SharedTools provider requires a framework version and RootBinding
from the existing trusted launch configuration. get_state uses the pinned version
explicitly; internal callers can request a version using the keyword argument
framework_version. Unknown versions fail without fallback. MCP tool arguments
still cannot supply roots or versions, and public tool schemas are unchanged.

Before importing the selected installed pair, verified_reader compares their
package bytes with the verified M03.1 framework resources. It verifies the pinned
CONTROL_PLANE_SCHEMA.md and STOP_RULES.md contracts and checks static module
bindings. Resource metadata decoding now reuses access.strict_object directly,
so identity resolution does not first import the operation guard being verified.
There is no duplicate parser, journal/ownership algorithm or governance engine.

Only static package imports execute. Present local copies of the selected pair,
their package initializer, tooling distribution manifest and the two contracts
are read as data through existing bounded actual-handle containment checks.
Executable and manifest bytes must match the pinned canonical resource. The two
text contracts permit CRLF/LF equivalence, matching standalone text-reader
semantics; all other content changes are rejected. Missing copies are allowed:
MCP already did not require local executable files. A present customized manifest
is conservatively incompatible even if the customization concerns another tool;
this slice does not interpret arbitrary customized distributions. Unsafe links,
unreadable files and malformed object types fail rather than count as absence.

Compatibility is rechecked before and after state inspection. It never modifies
local tools or contracts to make them compatible. Local executable content is
never dynamically imported, including when a file contains a canary script.

## State, authority and operations

The existing reader parses the exact 21 recorded strings. A Blocked=YES state is
returned literally; this read operation does not authorize work or invent new
schema/value validation. Malformed tables, invalid encodings and the existing
input/output limits retain their prior behavior and sanitized public errors.

The unchanged operation guard observes local OWNER/HEAD metadata, rejects
incomplete/conflicting ownership and checks the epoch again after reading. The
MCP adapter retains its stronger actual-handle metadata and control-plane reads.
State, approvals, journals and evidence remain local; immutable hashes and launch
declarations are not cryptographic human authentication or adoption authority.

Existing standalone instance tools retain their original FW-0011 code and local
paths. Their standalone execution is not routed through this provider. Normal
scaffolds still contain every existing executable and framework artifact.

## Boundaries and next extraction

Only the state-reader/operation-guard pair and directly required contracts are in
scope. Source promotion, intake writers, operator dispatch, recovery modules and
their authority-bearing workflows are not extracted. No writer authority, MCP
tool, network dependency, telemetry, migration or updater is introduced.

M03.3 can investigate explicit opt-in framework/instance binding metadata and
consumer path resolution for the selected static contracts, with continued local
customization detection and full-layout compatibility. Removing local tool or
contract copies requires a separately authorized slice and resolved canonical
inventory dependencies. Installed shared execution is not an OS security boundary.
All existing standard-user, local-STDIO, explicit-creation, per-launch replay,
manual-recovery and organizational approval limitations remain in force.
