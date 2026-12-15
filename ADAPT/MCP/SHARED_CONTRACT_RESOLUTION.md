# Shared contract resolution (M03.3)

This document retains the corresponding M03 slice design rationale. Current
release selection, arrangements and operator procedures are defined in
[RESOURCE_ARRANGEMENTS.md](RESOURCE_ARRANGEMENTS.md) and [INSTALLATION.md](INSTALLATION.md).

Runtime: 0.3.0. Framework remains ADAPT-FW-0011.
This opt-in development slice keeps every existing scaffold artifact and local
standalone execution path intact. It grants no approval, migration or mutation
authority and introduces no network dependency or automatic update mechanism.

## Explicit trusted launch binding

The existing trusted launch file gains schemaVersion 4 for one explicit instance
and shared-framework binding. Keep this file outside the instance, as with other
trusted launch configurations. Example (replace only the disposable local path):

```json
{
  "schemaVersion": 4,
  "instanceRoot": "D:\\authorized-disposable\\ADAPT",
  "frameworkBinding": {
    "frameworkVersion": "ADAPT-FW-0011",
    "resourceManifestSha256": "0fdce9b95c708cc8459b42bf4c1701bca0b70d9fba9d02b9c024ec1c931077c8",
    "resolutionMode": "SHARED_IMMUTABLE",
    "runtimeCapabilities": ["shared-state-reader-v1", "shared-contract-resources-v1"]
  }
}
```

Version, exact manifest identity, resolution mode and both capability identifiers
are mandatory. Extra/duplicate fields, duplicate capabilities, conflicts and
unsupported versions fail closed. There is no latest-version fallback. The
configuration is an operator declaration, not a second Control Plane, adoption
certificate or cryptographic human authentication mechanism. Existing schema 1,
2 and 3 launches do not acquire this binding from the installed runtime version.

## Bounded consumer interface

Only opted-in launches advertise two read-only MCP resources:

| URI | Consumer inputs |
| --- | --- |
| adapt-framework://contracts/ADAPT-FW-0011/state-inspection | CONTROL_PLANE_SCHEMA and STOP_RULES |
| adapt-framework://contracts/ADAPT-FW-0011/bounded-validation | STOP_RULES, HUMAN_APPROVAL_GATES, MUTATION_PERMISSION_MATRIX and canonical VALIDATION_REPORT_TEMPLATE source |

Use standard MCP resources/list and resources/read. Existing tool names, arguments,
outputs and schemas are unchanged. There is no arbitrary file, URI, path, shell,
template identifier or instance-root parameter. Responses identify the consumer,
framework/manifest and each exact canonical identifier, hash, kind and UTF-8 text.
Bundle text is limited to 96 KiB; the existing request/response frame bounds also
remain. Unknown identifiers and conflicts return bounded static error codes;
local conflict codes identify only an allowlisted canonical resource, never its
local path or private content.

The deterministic state-reader/operation-guard path now consumes the bound
state-inspection bundle. Its exact 21 field headings must match the unchanged
reader's schema. Existing guard/epoch/actual-handle enforcement remains intact;
this does not add semantic state transitions or command orchestration.

The bounded-validation bundle is the AI-facing input to a scoped validation
consumer. It provides immutable rules and a form source, without creating a
report, inventing evidence, granting approval or asserting QA independence.
Actual client retrieval is distinct from a model inference turn; acceptance
evidence records those separately.

## Precedence and template boundaries

Effective eligible contract bytes always come from the explicitly bound packaged
framework. Present local immutable copies are inspected only for compatibility;
CRLF/LF text representation differences are allowed, substantive differences fail
with LOCAL_RESOURCE_CONFLICT. They never silently shadow shared rules, and no
approved local customization is overwritten. Standalone launches retain their
existing local behavior and M03.2 compatibility checks.

The validation template is classified TEMPLATE_MATERIALIZED, not shared live
state. Retrieval explicitly returns its version-bound canonical TEMPLATE_SOURCE.
A local materialized template/report may contain legitimate customization or
instance values: it is preserved and never used as the canonical source. State,
source truth, decisions, approvals, workcell identities, effective workflows,
action bindings, evidence, handoffs and journals remain instance-local.

## M03.4 boundary

No local artifact is removed or declared lawfully optional by this slice.
SCAFFOLD_OUTPUT_CONTRACT, the canonical instance inventory, tooling distribution
and existing standalone/doctor consumers still require complete local layouts.
Runtime evidence that selected consumers can work without a copy is not authority
to omit it from an FW-0011 scaffold. The maintenance omission inventory separates
technical consumer independence from canonical permission and unresolved users.

M03.4 should first resolve that contract dependency in a separately authorized
scope, then introduce an explicitly permitted lightweight layout only if lawful.
Retain full standalone scaffolds, materialized outputs, all mutable/authority data
and layout-bound tooling. Do not generalize omission to the other immutable
resources. Organizational deployment approval and all existing standard-user,
local-STDIO, explicit-creation and security limitations remain required.
