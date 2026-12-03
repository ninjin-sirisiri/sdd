# Examples and Agent decisions in new individual architectural specs

Read from `skills/sdd-design/SKILL.md` section "Acceptance contract for new individual architectural specs".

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
Include decisions the agent made within the agreed goal and constraints that
affect later work or user-visible behavior, including numeric defaults. Leave
out details with no such impact.

Keep three categories distinct: human decisions, agent decisions, and
undecided items. Decisions outside `## Agent decisions` are human decisions.
Record undecided items separately, with their impact and when they must be
resolved. Do not put human decisions or undecided items in `## Agent decisions`.

Later phases must not treat `## Agent decisions` as human agreement. Their
specs determine what to do when one of those decisions needs to change.
