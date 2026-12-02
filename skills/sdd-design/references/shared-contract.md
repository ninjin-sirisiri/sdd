# Shared specification and later phases

Read from `skills/sdd-design/SKILL.md` section "Shared specification and later phases". SKILL.md keeps the first sentence and the rule against implementing on an undecided item; they are repeated here at their original positions.

When a backend or other earlier-phase design will be consumed by a later phase
(a frontend, a separate spec, or another plan), identify the shared contract
during design and record it in the earlier-phase spec. Use a recognizable
section; do not create a separate shared-spec file and do not require a fixed
heading. Record only what applies:

- the user operations and the expected success and failure results;
- the contracts later phases depend on: API, data meaning, permissions, state changes, and error behavior;
- settled items, and undecided items with the work they affect and when they must be resolved;
- what implementation settled or changed, and the constraints that remain.

This is not a checklist to ask the human item by item. Choose topics from the
intended use cases and the later phase's needs. For example, list ordering,
pagination, and delete cancellation belong before backend work that depends on
them. Page layout, colors, and component-local state can stay in frontend design
when they do not change the shared contract.

For a destructive operation, ask explicitly whether it is immediate and final,
or can be cancelled or undone, and what a failed or repeated operation returns.
A recommendation or an assumed non-goal is not the human's agreement.

Do not implement on top of an important undecided item by inventing agreement.
Choose investigation, a small probe, or a question to the human. Independent
work may proceed. Distinguish a deliberate deferral from an unnoticed decision.

### Starting a later phase

When starting a frontend or other later-phase design:

- Read the canonical earlier-phase spec and the implementation and tests it names.
- Do not re-ask facts that the spec, code, or tests already settle.
- Confirm only important unresolved items, contradictions, or new requirements, and state their impact.
- Reference the canonical spec path and the dependent scope in the later-phase spec. A summary or quoted constraint is fine, but do not edit the later-phase spec as an independent authority for the shared contract.
- When a change to the approved shared contract is agreed, capture it in a new owning spec as described in Existing documents; do not rewrite the approved documents.
- For UI-only changes, or changes with no later phase, do not require a fictional backend spec or new dependencies.

If an existing earlier-phase spec has no dedicated shared-contract section,
recover the known items from its documents, code, and tests. Do not rerun the
whole interview; confirm only the important open items.
