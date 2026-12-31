# Spec roadmaps

Read from `skills/sdd-design/SKILL.md` section "Spec roadmaps". The approval gate (the last paragraph of that section in SKILL.md) is repeated here at its original position.

When a goal is split into multiple specs, create or update a Spec roadmap before
the detailed interview or design of the next individual spec. Reuse an approved
roadmap when its split and dependencies still apply; starting another spec does
not by itself require a new roadmap or another roadmap approval. Explore enough
to justify the boundaries and dependencies, and ask only important open
questions needed to draft the roadmap without designing every piece upfront.
If the split becomes clear during an individual interview, pause that design
and take this step. Single-spec work, bounded changes, and spikes do not require
a roadmap.

Record:

- the overall goal, completion criteria, and non-goals;
- each spec's stable label, purpose, scope boundary, and observable completion
  criteria; distinguish existing spec paths from planned specs not yet written;
- dependencies and their reasons, the proposed design order, and the next spec
  to design; distinguish required ordering from a suggested order for independent
  pieces;
- which spec owns each cross-spec contract and which specs consume it;
- important unresolved items, their affected work, and when they must be resolved.

Keep the roadmap lightweight. Do not expand every spec into a detailed design,
implementation tasks, or a calendar. Shared behavior still belongs to its
canonical owning spec under Shared specification and later phases; the roadmap
identifies ownership and dependencies, not a second authority for API or other
contract details. Do not create placeholder individual spec files.

Write `docs/sdd/specs/YYYY-MM-DD-<topic>-roadmap.md`. Before writing, present the
overall goal, completion criteria, non-goals, split, and order, and get explicit
confirmation (see Confirm before saving). It uses the existing spec Target
category, not a new synchronization category. First take the `auto status`
branch in `<pack-root>/skills/sdd-design/references/target-companions.md`; with
auto authoring enabled, do not author the HTML, only run the check as described
there. Otherwise, after the Markdown edit,
author the body of the adjacent `.html` in a separate native file-edit operation
and run `html-docs finish`, following Target companions. Validate from the consuming
repository:

```text
python3 <pack-root>/scripts/html-docs check --paths docs/sdd/specs/YYYY-MM-DD-<topic>-roadmap.md docs/sdd/specs/YYYY-MM-DD-<topic>-roadmap.html
```

Present the saved roadmap and wait for explicit human approval before starting
the individual spec's detailed interview or design. A chat-only outline is not
the saved roadmap. Roadmap approval accepts the split and order, not any
individual spec, implementation scope, or permission to run sdd-plan or
sdd-execute. After approval, design the selected spec through the normal
interview and approval flow; do not automatically design all remaining specs.

At each later spec design, read the existing roadmap and the relevant canonical
specs, implementation, and tests. Reference the roadmap path and the selected
scope in the individual spec, and add actual spec paths to the roadmap as they
become available. Update the roadmap when scope boundaries, dependencies,
contract ownership, or the next design step change. Re-confirm important
changes to the agreed split or ordering before dependent design continues;
link-only updates do not need another approval round. For existing multi-spec
work without a roadmap, recover it from the settled documents and facts, then
obtain approval before the next individual design; do not reopen approved specs
or repeat settled interviews just to backfill it.
