# Operator-authorized MCP scaffold creation (M02.3)

Runtime: **0.3.0**. Pinned framework: ADAPT-FW-0011.

The default FW-0011 examples remain compatible. For explicit FW-0012 standalone
or shared-runtime selection and version-bound configuration, use
[RESOURCE_ARRANGEMENTS.md](RESOURCE_ARRANGEMENTS.md). No existing instance is adopted.

The existing version 1/2 launch formats remain read-only and discover exactly
adapt_state, adapt_capabilities and adapt_scaffold_plan. Guessing a creation tool
name or adding an approval flag does not enable mutation.

## Operator procedure

1. Using the installed operator CLI, prepare explicit parameters as documented
   in SCAFFOLD_CLI.md. Generate a **full CLI preview**, saving it outside workspace,
   target and project roots. Keep the trusted launch config outside those roots.

   ```powershell
   adapt-scaffold preview --parameters D:\Requests\river.parameters.json > D:\Requests\river.full-preview.json
   Get-Content -LiteralPath D:\Requests\river.full-preview.json -Raw
   ```

2. Review the actual resolved workspace/target/project/document, all parameters,
   frameworkVersion and templateIdentity, complete proposed inventory, conflicts,
   canProceed and the full before-state. Confirm that this exact creation is
   intended and that semantic responsibilities remain pending. Do not use the
   abbreviated MCP plan projection as a full creation plan. Read planSha256 from
   the reviewed preview; it is the engine's preview identity, not Get-FileHash of
   the JSON file's raw bytes.

3. Independently of MCP tool arguments, create a UTF-8 operator-controlled launch
   configuration with the matching paths and reviewed identity:

   ```json
   {
     "schemaVersion": 3,
     "scaffoldBinding": {
       "workspace": "D:\\Governance",
       "target": "D:\\Governance\\River_ADAPT",
       "projectDirectory": "D:\\Projects\\River",
       "document": "D:\\Projects\\River\\requirements.md"
     },
     "creationAuthorization": {
       "operation": "SCAFFOLD_CREATE",
       "previewFile": "D:\\Requests\\river.full-preview.json",
       "previewIdentity": "<exact 64-character lowercase planSha256>"
     }
   }
   ```

   Protect the runtime, config and preview with existing host controls. Stop any
   old launch and deliberately launch this configuration with
   `adapt-mcp --config D:\Requests\river.create.json`. Enabling the launch grants
   its connected MCP caller one attempt at this exact creation; it is not another
   interactive human-confirmation prompt. Do not edit or reformat the approved
   preview while the launch is active; its original bytes are rechecked.

4. The client may discover the fourth tool and call it with only the approved
   identity. After any attempt, disable/remove the creation-enabled registration
   and stop that server. A subsequent attempt requires a freshly generated,
   operator-reviewed preview and deliberate new launch authorization. Do not
   configure automatic retry/restart as a substitute for that review. Prefer a
   version 1/2 read-only launch after successful initialization, as needed for
   state inspection.

No unsigned PowerShell script, elevation, ACL adjustment or host security change
is required. The direct operator CLI creation path remains available unchanged.

## Exact creation tool schema

```json
{
  "type": "object",
  "properties": {
    "previewIdentity": {
      "type": "string",
      "minLength": 64,
      "maxLength": 64,
      "pattern": "^[a-f0-9]{64}$"
    }
  },
  "required": ["previewIdentity"],
  "additionalProperties": false
}
```

Name: adapt_scaffold_create. Annotations: readOnlyHint false,
destructiveHint false, idempotentHint false, openWorldHint false. The operation
creates exclusively and never overwrites an instance or unrelated files. The
schema accepts no paths, parameters, replacement plan, authority, approval flag
or natural-language confirmation. Tool annotations do not authorize anything.

Read-only tools remain available in a creation-enabled launch. Capabilities
report the pinned operation/parameters/framework/template/preview and before-state
identity, attemptState, attemptAvailable, one-attempt limit and false
durableReplayProtection. The fourth tool remains discoverable after consumption,
but further calls fail. Read-only launches continue reporting mutation support
false. Creation-enabled plan results accurately report the enabled scope.

## Execution, ownership and replay

The full preview must be valid at launch and must match the single trusted
binding. The server loads and freezes its parameters and exact preview identity.
Before mutation it rechecks the reviewed artifact's original bytes, directory
identities, current templates, project inputs, expected workspace/target
before-state and lack of conflicts by reconstructing the same shared preview.

The first creation call with a valid tool-call envelope consumes the per-launch
attempt, even if its tool arguments/hash/preflight fail. Concurrent invocations
are rejected by a non-blocking lock, not queued as retries. Work runs off the
STDIO event loop so competing calls can reach that rejection. Successful and
failed attempts both remain consumed. Malformed/oversized transport envelopes
are rejected before becoming creation attempts.

Mutation uses only the existing Scaffold.create implementation, including its
exclusive target/directory handles, OWNER marker, unchanged before-state checks,
exclusive file creation and internal validation. The adapter performs a final
post-creation validation as well. It returns CREATED_VALIDATED only after these
checks succeed. The result includes the approved identity, configured target,
framework version, actual validation, pending responsibilities and whether state
inspection requires relaunch. An absent-at-launch target is not silently adopted
as a state root. If an already-bound empty target retains its identity, the
existing reader can inspect its actual newly written Control Plane.

Interruption/error returns no successful creation result. The existing engine
retains partial files and OWNER when interrupted before its completion; ordinary
readers reject that incomplete state. A failure after engine completion still
retains all created files and reports failure without rollback or retry. Keep
the full preview, configuration, diagnostics and fixture. No automatic recovery,
deletion, repair, migration, source promotion or governing execution is offered.
Inspect the actual target and obtain separately scoped manual recovery decisions.
Losing a response or cancelling a call does not justify retrying; an in-flight
worker may finish and its attempt remains consumed.

## Authority limits

The independent authorization boundary is the existing trusted operator launch
configuration outside MCP arguments. This assumes the operator controls the
configuration/runtime/preview and the MCP caller cannot replace them. A file,
hash or same-user process does **not** cryptographically authenticate a human.
Someone able to alter those trusted inputs or installed code can defeat this
trust assumption. No human-authentication claim is made.

Replay protection is **per process launch**, not a durable cross-process or
cross-launch consumption ledger. Separate processes have separate counters.
Reusing a configuration after a failure that made no filesystem changes may
technically pass launch checks again; fresh operator review is a required
procedure, not a cryptographically enforced review history. Supervisors must not
silently restart a creation-enabled launch as an automatic retry. Existing
exclusive filesystem ownership/conflict checks prevent overwrite but do not
establish a durable authorization ledger. No competing transaction/governance
engine was introduced.

Scope remains Windows-only creation, one empty/absent direct-child target,
separate application project, pinned FW-0011/templates and existing bounds.
No application source, host permissions, firewall, AppContainer or execution
policy is modified. No subprocess, listener, outbound dependency or telemetry is
introduced. Human/AI discovery, extraction, approvals, source promotion and
onboarding remain pending. These application controls are not an OS sandbox or
universal network-isolation guarantee. AI-client inference traffic is outside MCP
network guarantees; organizational software/security/AI/data approval still
applies to company use. This MCP package does not publish or adopt a new framework release.
