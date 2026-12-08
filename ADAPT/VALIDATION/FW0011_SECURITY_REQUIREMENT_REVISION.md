# FW-0011 revised M01 security requirement

Authority: explicit Human Owner direction, 2026-12-08, direct release engineering.
This prospective security-contract revision supersedes the original mandatory
OS-enforced network-denial qualification; it does not turn failed tests into PASS.

The revised mandatory checks are: no application-initiated outbound connection;
no network listener; no server-side LLM call; no remote ADAPT service dependency;
no telemetry; successful installed operation under a standard user account;
no elevation requirement; no host security configuration change; and no existing
filesystem permission change during normal installation or operation.

Use source/dependency review and non-elevated runtime observation. Keep local
STDIO only, explicit trusted launch configuration, read-only access, actual-file
and root validation, bounds, denial of unsupported arguments and all existing
application containment restrictions. Do not introduce a network capability.

Original A9 OS-isolation requirement:
SUPERSEDED_BY_REVISED_SECURITY_REQUIREMENT.
Historical AppContainer qualification: NOT_QUALIFIED / DEFERRED.
Preserve the original criterion, failed attempts, diagnoses and cleanup evidence.
Do not perform another elevated AppContainer test. OS sandboxing is optional,
environment-specific hardening under the deploying organization's controls.

A focused observer established a concrete violation of the revised no-listener
check: Python's Windows event-loop self-pipe briefly bound/listened/connected on
loopback. Alternate default backends also used Python's TCP socketpair fallback.
The minimal product correction selects pinned Winloop in a worker thread, whose
IOCP wakeup path avoids that TCP self-pipe. This changes only Windows scheduling,
not the parser, access boundary, one-tool contract, capabilities or target writes.
The formerly tested unissued 0.1.0 wheel remains preserved; rebuilt 0.1.0 assets
must carry their new hashes and focused validation. Retain the 631 prior passing
engineering methods and rerun only materially affected MCP checks.

Normal distributions must contain no privileged security-test harness and must
not provision profiles, request administrator access, alter existing ACLs,
change firewall/execution policy, disable or circumvent endpoint controls.
Record source review, exact dependency hashes, standard-token install/runtime,
process-scoped network observation and preservation evidence in the release.
Finite observation and application guards are not universal network isolation.

AI-client inference traffic is outside the MCP server's network guarantees.
Company deployment remains subject to organizational software, security,
AI-usage and data-handling approval. No existing instance is adopted here.
