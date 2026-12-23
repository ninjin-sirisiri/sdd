# Target companions

Read from `skills/sdd-design/SKILL.md` section "Target companions". SKILL.md keeps the gate (author the HTML in a separate operation, then run the validator); it is repeated here at its original position.

The synchronization contract applies only to `CONTEXT.md`, `docs/adr/*.md`,
`docs/sdd/specs/*.md`, and `docs/sdd/plans/*.md`. Each Target document has an
adjacent same-stem `.html` Agent-authored HTML companion. Markdown remains the
source of truth, and the shared stylesheet is `docs/sdd/assets/sdd.css`.

## Default architectural spec path

Run Confirm before saving. For an architectural spec without a requested path:

Then write `docs/sdd/specs/YYYY-MM-DD-<topic>-design.md`, author the adjacent `.html` companion in a separate native file-edit operation with the current source digest, and run `python3 <pack-root>/scripts/html-docs check --paths docs/sdd/specs/YYYY-MM-DD-<topic>-design.md docs/sdd/specs/YYYY-MM-DD-<topic>-design.html`.

## After a successful Canonical Markdown edit

1. Compute the current source digest and put it in the HTML head, as the reference describes.
   Read the exact Markdown bytes, including line endings, trailing whitespace,
   and the final newline. Put the current lowercase SHA-256 value in the HTML
   head as `<meta name="sdd-source-digest" content="sha256:<64 lowercase hexadecimal characters>">`.
2. Author the adjacent HTML companion in a separate native file-edit
   operation. Do not edit the Markdown and HTML in one tool call or patch, and
   never invoke the retired Markdown-to-HTML renderer.
3. Run the common validator from the consuming repository:

   ```text
   python3 <pack-root>/scripts/html-docs check --paths <target>.md <target>.html
   ```

The companion must preserve source facts, visible content, headings, code,
lists, tables, links, and reading order. The validator owns synchronization,
security, structure, and text-fidelity decisions; it does not create or repair
HTML. A missing companion for an existing Target document requires explicit
`html-docs bootstrap <target>.md` before separate authoring.

## Edits that do not change meaning

An edit that does not change meaning, such as adding a link or fixing a typo,
needs no new approval round. State what changes and why, then make it.
