# Acceptance contract for new individual architectural specs

Read from `skills/sdd-design/SKILL.md` section "Acceptance contract for new individual architectural specs".

In the Markdown, include the declaration `` **Acceptance contract:** `sdd-ac-v1` ``
and a top-level `## Acceptance Criteria` section. Apply this format regardless
of whether mechanical acceptance checks are enabled. It is not required for
roadmaps, bounded changes, or spikes.

Write each condition on one line in the form `` - `AC-01`: Nonempty condition ``:
`- `, the inline-code ID, `: `, then nonempty condition text. IDs consist of
`AC-` and at least two ASCII digits and are unique within the spec. An ID
identifies a condition together with the spec path, not across specs by itself.
List the current required behavior, prohibited substitutes, and evidence of
completion that need verification. Give independently verifiable results
separate conditions. Do not assign IDs to background, future wishes, or routine
work notes.
