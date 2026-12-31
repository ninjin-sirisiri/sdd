# Examples and Agent decisions in new individual architectural specs

Read from `skills/sdd-design/SKILL.md` section "Acceptance contract for new individual architectural specs".

Follow "Confirm before saving" in SKILL.md for the exception to the ordinary preview.

## Drafting the spec

Spec must record: classification, chosen approach, architecture, components, data flow, error handling, testing, goals/non-goals, consuming paths, any numeric defaults, negative requirements, or ordering guarantees that did not earn an ADR, and the shared contract when a later phase depends on it.

The new spec must stand on its own for the current
requirements and acceptance criteria, including the conditions that still
apply.

## Required headings

Every new individual architectural spec must include top-level `## Examples`
and `## Agent decisions` sections. Use these exact English headings regardless
of the language of the rest of the spec. These sections are not required for
roadmaps, bounded changes, spikes, or existing specs.

## Examples

Use one bullet per main scenario describing what happens from the user's
perspective. Preserve the examples shown to the human before saving.

## Agent decisions

Carry over the list shown to the human before saving. Put one bullet per
decision on its own line, with its reason. If there are none, write "None".
List in-scope reversible decisions affecting users or later work, including
numeric defaults.
Include decisions the agent made within the agreed goal and constraints that
affect later work or user-visible behavior, including numeric defaults. Leave
out details with no such impact.

Keep three categories distinct: human decisions, agent decisions, and
undecided items. Decisions outside `## Agent decisions` are human decisions.
Record undecided items separately, with their impact and when they must be
resolved. Do not put human decisions or undecided items in `## Agent decisions`.
A detail that restates or follows from an agreement is part of that agreement.
For example, if the human agreed "export as CSV", then "separate fields
with commas" follows from it. Write it with the requirements, not in `## Agent decisions`.

Later phases must not treat `## Agent decisions` as human agreement. Their
specs determine what to do when one of those decisions needs to change.

Write what happens until an open item is decided, inside that open item. For
example, "Undo is not implemented in this spec until it is decided" belongs
with the open item about undo. Do not write that handling in requirements,
acceptance criteria, or `## Agent decisions`, or record an agent decision
justified by the open point. A non-goals section may only refer to the open
item; do not restate the handling there.

## Quint

Every new individual architectural spec has one `**Quint:**` line, and a spec
with `**Quint:** required` also has `quint` blocks and a `## Quint check`
section. `<pack-root>/skills/sdd-design/references/quint.md` says when and how.
A spec that changes rules of an earlier spec also has a `## Changed rules`
section, as that file says.

## Self-review

Self-review: no placeholders, no contradictions, one interpretation per requirement, scope that fits one plan.
