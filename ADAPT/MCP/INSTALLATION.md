# Install, upgrade and remove adapt-mcp 0.2.0

Release tag: ADAPT-MCP-0.2.0. Distribution: attached GitHub wheel and source
archive; no PyPI publication is claimed. Framework resources are pinned to
ADAPT-FW-0011, commit e60a08d90b08c6cf232339391c4069a23c91513e. This package
does not update the framework release or adopt/migrate any existing instance.

## Standard-user installation

Use a dedicated Python 3.11 Windows x64 environment in an operator-authorized
directory. Download the wheel, runtime lockfile, SHA256SUMS.txt and documentation
from the release. Verify every asset against the manifest before installation.
The SHA256 manifest binds bytes; it is not a signature or human authentication.
The lockfile pins the qualified Windows/CPython 3.11 dependency wheels. Obtain
those approved artifacts in a wheelhouse for offline installation. No privileges,
ACL changes, execution-policy changes or firewall/AppContainer setup are needed.

```powershell
python -m venv D:\Tools\adapt-mcp
& D:\Tools\adapt-mcp\Scripts\python.exe -m pip install --no-index --find-links D:\Downloads\wheelhouse --require-hashes -r D:\Downloads\requirements-runtime-windows-py311.lock
& D:\Tools\adapt-mcp\Scripts\python.exe -m pip install --no-index --no-deps D:\Downloads\adapt_mcp-0.2.0-py3-none-any.whl
& D:\Tools\adapt-mcp\Scripts\python.exe -m pip check
```

The application is network-independent. An online package installer may contact
its configured package index; that installer traffic is distinct from MCP runtime
traffic. The offline commands above require no package-index access. Use existing
organizational controls for Python, installer tooling and approved artifacts.

## Configure a read-only launch first

Protect the installed code and trusted operator configuration with existing host
controls. For an existing authorized instance, place this UTF-8 configuration
outside the instance and launch the installed executable:

```json
{"schemaVersion":1,"instanceRoot":"D:\\Governance\\Aster_ADAPT"}
```

```powershell
& D:\Tools\adapt-mcp\Scripts\adapt-mcp.exe --config D:\Profiles\Aster\state.json
```

Version 1/2 launches expose exactly three read-only tools. Version 2 supports
planning for an empty/absent external target; see MCP_PREPARATION.md. Explicit
operator-controlled version 3 authorization additionally exposes one pinned
creation attempt; see MCP_CREATION.md. Never enable creation merely because an
AI provided an approval flag or tool annotation. MULTI_INSTANCE.md covers one
installation and independent per-project Codex profiles.

## Upgrade from 0.1.0

Stop the MCP server first. Preserve the old wheel, trusted config and instance
artifacts. Verify the new assets, then install 0.2.0 into the existing dedicated
environment using the same approved dependency lock. Runtime dependencies remain
unchanged from the qualified 0.1.0 distribution.

```powershell
& D:\Tools\adapt-mcp\Scripts\python.exe -m pip install --no-index --find-links D:\Downloads\wheelhouse --require-hashes -r D:\Downloads\requirements-runtime-windows-py311.lock
& D:\Tools\adapt-mcp\Scripts\python.exe -m pip install --no-index --no-deps --upgrade D:\Downloads\adapt_mcp-0.2.0-py3-none-any.whl
& D:\Tools\adapt-mcp\Scripts\python.exe -m pip check
```

Relaunch using the original version 1 configuration: its 21-field adapt_state
contract remains compatible and read-only. Additional read-only discovery tools
are visible; creation is not enabled automatically. Upgrade changes only the
package/environment. It does not edit trusted profiles, application/Git files,
instances, source truth or framework contracts. Do not automatically adopt or
migrate any existing instance. Reassess a separately authorized deployment under
the deploying organization's software/security/AI/data policies.

## Uninstall

Stop the server and remove its explicit client registration if no longer needed.
Uninstall only the package from the dedicated environment:

```powershell
& D:\Tools\adapt-mcp\Scripts\python.exe -m pip uninstall -y adapt-mcp
```

This leaves runtime dependencies, operator profiles and instances intact. Remove
a dedicated environment only after checking its exact path and ensuring it is
not shared. Do not delete or repair an instance as part of uninstallation. If an
authorized creation was interrupted or its result is uncertain, retain target,
OWNER, full preview/config and diagnostics for separately scoped manual recovery;
do not automatically retry, rollback or migrate it.

## Qualification and limits

Windows-qualified creation, external governance layouts only, empty/absent output
target, one trusted binding per launch and existing bounded I/O/inventories.
Semantic discovery/extraction, approvals, source promotion and onboarding remain
pending. Per-launch replay protection is not durable across restarts/processes;
fresh operator review remains required. Trusted files/same-user processes do not
cryptographically authenticate a Human Owner. No universal network isolation or
OS sandbox is claimed. Connected AI-client inference traffic is outside MCP
guarantees. Organizational deployment approval remains required.
