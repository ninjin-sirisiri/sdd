# Target companions

Read from `skills/sdd-design/SKILL.md` section "Target companions". SKILL.md keeps the gates (no HTML from you where auto authoring is enabled; otherwise author the HTML in a separate operation, then run the validator); they are repeated here.

The synchronization contract applies only to `CONTEXT.md`, `docs/adr/*.md`,
`docs/sdd/specs/*.md`, and `docs/sdd/plans/*.md`. Each Target document has an
adjacent same-stem `.html` Agent-authored HTML companion. Markdown remains the
source of truth, and the shared stylesheet is `docs/sdd/assets/sdd.css`.

## Choose the route first

On Claude Code, before writing a companion, run this from the consuming repository root and read `auto.status` in its output:

```text
python3 <pack-root>/scripts/html-docs auto status
```

- `enabled`: follow "With auto authoring enabled". Skip `finish`, `bootstrap`, and HTML authoring.
- `disabled`: skip that section and follow the others.
- `unreadable`: tell the human the cause in `message` and stop. Do not write HTML.

On any other host, do not run it; follow the `disabled` steps whatever the repository has chosen.

Run `html-docs auto enable` or `html-docs auto disable` only when the human asks you to, never to get past a refusal or a failure.

## The part that sdd adds

You write only the body. sdd automatically adds the CSS, the source digest, and
the security policy to every companion, between the notes `sdd:auto-start` and
`sdd:auto-end`. A page that grows by a long `<style>` block is normal: do not
read that block to correct it, and do not edit or remove it. If it was damaged,
`html-docs finish <target>.md` or `html-docs restyle <target>.md` puts it back.

To change the look of the pages, edit `docs/sdd/assets/sdd.css`, then run
`python3 <pack-root>/scripts/html-docs restyle --all`. It changes only the CSS and
the security policy, calls no model, and works with auto authoring too. A page
whose text and digest are unchanged can be committed without its Markdown. Older
CSS in a page does not block a check or a commit. A page that still links to its
CSS is refused once its Markdown changes; the message names the command.

## With auto authoring enabled

A separate HTML worker writes the companion. A `Write`, `Edit`, or `MultiEdit` of it is refused; do not produce it through the shell or another AI either.

1. Save the Markdown. A `Write`, `Edit`, or `MultiEdit` starts the creation.
2. Run this from the consuming repository root as a single command, with both paths and the Bash `timeout` set to `600000`:

   ```text
   python3 <pack-root>/scripts/html-docs check --paths <target>.md <target>.html
   ```

   It waits for the creation, or starts it when none is running (for example after a shell edit), then validates. This can take minutes, so the default two-minute timeout would cut it off.
3. On `allow`, continue. On `deny`, or a hook message that HTML was not created, tell the human the reason, the remaining problems, and the command `python3 <pack-root>/scripts/html-docs author <target>.md`, then stop. Do not write the HTML yourself or have another AI write it. Run `author` only when the human asks.
4. To commit, run `git add` for the Markdown, its HTML, and a new `docs/sdd/assets/sdd.css`, then `git commit` as a separate command, with nothing chained to it and no `-a` or paths. The commit hook waits up to 10 minutes for HTML and names any file still to add.

A companion whose text changed cannot be committed without a change to its Markdown, so a page only rebuilt by `author` stays uncommitted until the Markdown changes. Tell the human; do not get around the check.

## Default architectural spec path

Run Confirm before saving. For an architectural spec without a requested path:

Then write `docs/sdd/specs/YYYY-MM-DD-<topic>-design.md`, author the adjacent `.html` companion in a separate native file-edit operation, and follow "After a successful Canonical Markdown edit" through `html-docs finish` and `python3 <pack-root>/scripts/html-docs check --paths docs/sdd/specs/YYYY-MM-DD-<topic>-design.md docs/sdd/specs/YYYY-MM-DD-<topic>-design.html`.

With auto authoring enabled, write only the Markdown at that path, then follow "With auto authoring enabled".

## After a successful Canonical Markdown edit

These steps are for the `disabled` route and other hosts.

1. Save the Markdown.
2. In a separate native file-edit operation, save the adjacent `.html` with only
   the content of `<body>`. Do not write the CSS, the source digest, the security
   policy, the heading `id`s, or the outline: sdd adds them in step 3. Put each
   `h2` of a spec in a `<section>`, an ADR in one `<article>`, each plan Task in
   `<article data-task-number="N">`, and glossary terms in `<dl>`; give a table a
   `<caption>` and its `<th>` a `scope`. HTML-escape text. Do not edit the
   Markdown and HTML in one tool call or patch, and never invoke the retired
   Markdown-to-HTML renderer.
3. From the consuming repository root, run this as a single command; do not chain
   it with other commands:

   ```text
   python3 <pack-root>/scripts/html-docs finish <target>.md
   ```

   It checks the body against the current Markdown, then adds the rest and saves
   the page. If it is refused, the HTML is unchanged: fix every reported problem
   in the body, save it, and run the command again; do not change the Markdown.
4. Run the common validator from the consuming repository:

   ```text
   python3 <pack-root>/scripts/html-docs check --paths <target>.md <target>.html
   ```

The companion must preserve source facts, visible content, headings, code,
lists, tables, links, and reading order. The validator owns synchronization,
security, structure, and text-fidelity decisions; it never writes the body for
you. A missing companion for an existing Target document requires explicit
`html-docs bootstrap <target>.md` before separate authoring.

## Edits that do not change meaning

An edit that does not change meaning, such as adding a link or fixing a typo,
needs no new approval round. State what changes and why, then make it.
