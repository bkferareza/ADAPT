# Shared framework resource foundation (M03.1)

This document retains the corresponding M03 slice design rationale. Current
release selection, arrangements and operator procedures are defined in
[RESOURCE_ARRANGEMENTS.md](RESOURCE_ARRANGEMENTS.md) and [INSTALLATION.md](INSTALLATION.md).

Runtime: `0.3.0` (provisional M03 target: `0.3.0`).
Baseline: published `ADAPT-MCP-0.2.0`, commit
`48f7245d93c654b5c0512e5c2865466b51ddd068`.
Framework binding remains `ADAPT-FW-0011`, commit
`e60a08d90b08c6cf232339391c4069a23c91513e`.

The existing `scaffold_data/RESOURCE_MANIFEST.json` and its 140 packaged files
remain the canonical resource source. No framework rules, starter bytes,
instance layouts, MCP tools, launch permissions or adoption behavior change.
The resource layer has no network, update, migration or execution API.

## Ownership inventory

`adapt_mcp/framework_resources.json` records every resource identifier, published
hash, classification, actual consumers, reason and dependency constraints. It is
an annotation of the existing bundle, not a replacement framework contract.

| Classification | Count | Meaning |
| --- | ---: | --- |
| SHARED_IMMUTABLE | 27 | Version-bound generic contracts, explicit-root tooling modules and distribution metadata |
| TEMPLATE_MATERIALIZED | 42 | Forms, rules and references copied or completed as instance-local files |
| INSTANCE_MUTABLE | 46 | Project records, control state, plans, contracts, evidence and customizations |
| INSTANCE_BOUND | 25 | Identity/authority/routing/dispatch bindings and tools with layout-derived roots |
| UNRESOLVED | 0 | No current resource requires an unknown ownership disposition |

Classification accounts for actual use after generation. For example, generic
governance rules acquire a project header, the control-plane starter becomes live
state, scope rules acquire routing, and action prompts consume local authority.
Those files cannot become shared live truth merely because their starter bodies
look generic. Recovery modules derive workspace/synthetic paths from their own
locations and retain their existing disabled/authorization gates.

## Internal API and integrity

```python
from adapt_mcp.framework_resources import FrameworkResources

resources = FrameworkResources('ADAPT-FW-0011')
identities = resources.inventory()  # frozen records, sorted identifiers
schema = resources.resolve(
    'CANONICAL_STARTERS/15_COMMANDS_AND_DRIVERS/CONTROL_PLANE_SCHEMA.md')
```

Version selection is mandatory and exact. Missing, unknown and unsupported
versions fail; `latest` is unsupported. Identifiers are exact, case-sensitive
members of the pinned inventory, not caller-supplied filesystem paths. Traversal,
absolute paths, streams, aliases, extra files and unknown identifiers fail before
resource IO. Existing bounded actual-handle reads reject reparse points, links,
hard links and unsafe artifacts.

The resolver pins the exact published resource-manifest SHA256 and classification
metadata SHA256, validates their version/commit/inventory bindings, and checks
content against its published hash on every read. A modified resource plus a
rewritten local manifest cannot redefine a supported release. Missing or corrupt
content fails closed. These are package-integrity checks, not signed provenance,
proof of approval, human authentication or an OS-enforced security boundary.

`resolve()` accepts only SHARED_IMMUTABLE identifiers. It returns bytes and grants
no permission to execute tooling. `materialization_sources()` is an internal
scaffold integration returning all verified canonical inputs and a fresh copy of
the existing manifest. Mutable/bound starter inputs are available only in that
materialization context; they do not become shared live instance artifacts.
The existing internal scaffold resource-root fixture hook is retained; it is
never exposed through MCP or CLI parameters and accepts only the pinned bundle.

Scaffold rendering, placeholder handling, inventory generation, preview bindings,
guarded creation/recovery and distribution validation remain in their existing
components. The original template identity algorithm is unchanged. Every
framework artifact is still materialized in each generated instance.

## Remaining dependencies and M03.2 candidates

The 27 immutable resources are candidates for investigation, not authorization to
remove their instance copies. Begin with static command grammar, control-plane
schema, stop/permission/approval contracts and the read-only state-reader/operation
guard pair. Consumers still expect canonical local paths and sibling imports;
their path bindings and conformance checks must be addressed before extraction.
Root-parameterized mutation modules remain subject to existing scoped authority;
immutable source classification does not make their operations read-only.

Project-header rules and reusable forms can be studied as separate canonical
source versus locally materialized layers, preserving customization semantics.
Do not externalize mutable records, authority bindings, dispatch prompts or
layout-bound recovery modules without resolving their recorded dependencies.
The tooling manifest retains its historical `framework_version` value and
FW-0011 `release_framework_version` verbatim. Framework history/status text is
not evidence of instance adoption or an approval.

All 0.2.0 security limitations remain: local STDIO, no runtime network dependency,
standard-user operation, no host security changes, explicit scoped creation,
per-launch replay protection, manual interruption recovery, no cryptographic
human authentication and no universal OS isolation. Connected AI-client inference
traffic is outside MCP network guarantees. Organizational approval remains
required. Framework adoption remains explicit; publication does not migrate instances.
