# ADAPT Framework

STATUS: DRAFT
VERSION: {{ADAPT_VERSION}}
PROJECT: {{PROJECT_NAME}}
INITIALIZED: {{INITIALIZATION_DATE}}

## Purpose

This folder contains the ADAPT governance instance for {{PROJECT_NAME}}. ADAPT (Adaptive Delivery Protocol and Tracking) separates software delivery concerns into discrete governance lanes, each with defined authority, mutation scope, and evidence requirements.

## Operating Model

ADAPT runs on the Atomic Handoff Dispatch principle:
1. Recover current state
2. Locate active handoff or control plane
3. Validate authority
4. Estimate job size
5. Compute minimum safe context
6. Generate or attach Context Pack
7. Decide: execute, split, block, or route
8. Execute only if authorized and atomic
9. Produce evidence
10. Produce Context Delta
11. Emit next handoff
12. Update control plane
13. Stop

## Key Invariants

- Director routes work; Director does not implement.
- Workcells implement within their assigned scope; they do not assign themselves work.
- QA validates independently; developer self-validation is not QA signoff.
- Context Steward selects minimum safe context; Context Steward does not execute implementation.
- Handoffs must be emitted before a lane stops; silent continuation is forbidden.

## Folder Structure

```
ADAPT/
â”œâ”€â”€ 00_FRAMEWORK/           â€” governance rules, role model, glossary
â”œâ”€â”€ 01_SOURCE_TRUTH/        â€” requirements, business items, acceptance criteria
â”œâ”€â”€ 02_DIRECTOR_LANE/       â€” intake, routing, control plane, gaps, blockers
â”œâ”€â”€ 03_WORKCELLS/           â€” onboarded person-role workcells
â”œâ”€â”€ 04_INTEGRATION/         â€” contracts, pipeline, merge readiness
â”œâ”€â”€ 05_VALIDATION/          â€” QA strategy, test cases, defects, signoff
â”œâ”€â”€ 06_HANDOFFS/            â€” active, consumed, archived handoffs
â”œâ”€â”€ 07_GUARDRAILS/          â€” enforcement rules for each guardrail
â”œâ”€â”€ 08_TEMPLATES/           â€” reusable templates for ADAPT artifacts
â”œâ”€â”€ 09_CHALLENGE_LANE/      â€” challenge register and challenge reports
â”œâ”€â”€ 10_CONTEXT_ECONOMY/     â€” context packs, deltas, budgets, stale context
â”œâ”€â”€ 11_ONBOARDING/          â€” onboarding rules, role-to-workcell map
â”œâ”€â”€ 12_JANITOR/             â€” stale artifact detection, cleanup, archival
â”œâ”€â”€ 13_PLANNING/            â€” milestones, capacity, roadmaps, sequences
â”œâ”€â”€ 14_MEMORY_BANK/         â€” reference index and notes (not live authority)
â””â”€â”€ 15_COMMANDS_AND_DRIVERS/ â€” command registry, action prompts, routing
```

## References

- GOVERNANCE_RULES.md â€” operational governance rules
- 02_DIRECTOR_LANE/PROJECT_CONTROL_PLANE.md â€” current project state
- 15_COMMANDS_AND_DRIVERS/COMMAND_REGISTRY.md â€” supported ADAPT commands


## Candidate resource arrangement
See the pinned RESOURCE_RESOLUTION_CONTRACT.md. The local .adapt-framework.json
declares STANDALONE or SHARED_RUNTIME; it grants no execution/approval authority.
