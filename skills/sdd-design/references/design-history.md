# Recorded design history

Read from `skills/sdd-design/SKILL.md` section "Confirm before saving", subsection "Recorded history (both paths)". SKILL.md keeps the search command, the recorded-answer prohibitions, and the `unavailable` stop; they are repeated here at their original positions.

Where this checkout records design history, search the case before writing:

```text
<pack-root>/scripts/design-history search --case <case>
```

Ask design questions through the recording form when the host provides it, and
use the case ID you searched. A question asked only in free chat is not
recorded, so it cannot be reconciled later.

- OpenCode V2: the `design_question` tool.
- Claude Code: `AskUserQuestion` with
  `metadata: {"source": "sdd-design:<case>"}`. Leave the answer fields to the
  person. The hook's message after the reply says whether it was recorded; a
  `NOT recorded` or `not enabled` message means it was not. Recording needs a
  per-checkout opt-in,
  `python3 -B <pack-root>/scripts/design-history enable --host claude-code`.
  Run it only when the person asks for recording.

Use `--query` for a topic and `--question-id` for one question. Search the case
this design will use, and treat another case's answer as unrelated evidence
until the person says it applies. Branch on the JSON `status`, never on an empty
`results`:

- `ok`: compare every planned statement that the history covers against the
  recorded question and answer.
- `no-matches` (exit 3): the recorder is healthy and nothing matched this
  filter. Treat the point as unsettled only if the design still needs it; do
  not conclude that no answer exists.
- `no-database` (exit 4): recording never ran here. Say automatic recording is
  absent and use the current conversation and approved documents.
- `recording-unavailable` (exit 5): the recorder is stopped or failed, so an
  empty result is not silence. Say so and recover before relying on it.
- `unavailable` (exit 5): the store cannot be read. Stop and report the cause;
  do not guess at the answers.
- `invalid` (exit 2): the filter or request is wrong. Fix it; do not read it as
  "no answers".

Exit codes are 0 ok, 2 invalid, 3 no-matches, 4 no-database, 5 unavailable,
6 Git-refused. `design-history status` reports when the store is Git-refused
(exit 6): fix the ignore rule or untrack the database before recording.
Recorded answers are excerpts of what the person said: evidence to reconcile
agreement, not approval of a document. Never rewrite a raw record, and never
treat your reading of an answer as the person's words or consent. Imported past
logs (`--source design-history.import`) are excerpts the person chose; they are
the same kind of evidence. Import only a named log and case: show
`import-preview` pairs and exclusion reasons, and run `import-confirm` with the
same arguments only after the person agrees that those pairs may be used.

A recorded answer is evidence of what the person said, not a replacement for an approved document.

## When recording is not enabled

Use this fallback under "Confirm before saving" in SKILL.md.

On a host without recording support, or in a checkout where recording is not
enabled, say plainly that automatic recording is absent. Use the current
conversation and the approved documents for the same confirmation. Every
protection above still applies except the recorder-specific stop.
