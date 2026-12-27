# sdd

Skill pack for spec-driven development on Cursor, Claude Code, and OpenCode.

Markdown remains the source of truth. A Target document has an HTML companion beside it. Install this repository as a whole pack; do not copy a single `SKILL.md`.

By default there is no automatic HTML generation or repair: the agent authors each companion in a separate operation. On Claude Code, a repository can opt in to [HTML auto authoring](#html-auto-authoring) instead. The author of a companion owns its semantic structure and visual hierarchy, while the shared stylesheet owns presentation. Companions are static, safe to open locally, and are not a place to embed scripts.

Python 3.11+ is required for `scripts/`. `gh` is required only for finish options 2 and 4.

## Artifact Contract

The Target documents are exactly:

- `CONTEXT.md`, paired with adjacent `CONTEXT.html`
- `docs/adr/*.md`, each paired with an adjacent same-stem `.html`
- `docs/sdd/specs/*.md`, each paired with an adjacent same-stem `.html`
- `docs/sdd/plans/*.md`, each paired with an adjacent same-stem `.html`

Other Markdown files, including `README.md`, skill text, and `docs/superpowers/`, are outside this synchronization contract. The shared stylesheet is `docs/sdd/assets/sdd.css`; copy the pack-owned `assets/sdd.css` there when setting up a consuming repository, or let [`html-docs prepare`](#authoring-workflow) place it when it is missing.

Every Agent-authored HTML companion records the exact current Canonical Markdown digest in its head:

```html
<meta name="sdd-source-digest" content="sha256:<64 lowercase hexadecimal characters>">
```

The digest covers the exact Markdown bytes, including line endings, trailing whitespace, and the final newline. Each companion must also have a language-specific `html` element, UTF-8 charset, viewport, title, restrictive CSP, one shared CSS link, a leading skip link, a document-kind `header`, and a focusable `main`. Preserve source facts, visible content, headings, code, lists, tables, links, and reading order. Use only static semantic HTML and same-repository resources. Pages made by [HTML auto authoring](#html-auto-authoring) follow their own contract, which allows reorganizing the content.

## Semantic reconstruction (semantic-v1)

The strict contract above is the default and is unchanged. A Target can opt in to the additive `semantic-v1` contract by putting `<meta name="sdd-html-contract" content="semantic-v1">` in its companion head. An unknown contract value is rejected; it never falls back to strict inspection silently.

`scripts/sddlib/html_units.py` is the common lossless source scanner. It splits the exact Markdown bytes into source units for headings, paragraphs, nested list items, table header and body cells, fenced and indented code, inline code, links, images, and glossary terms and Avoid entries. Each unit records its kind, parent, stable ID, and half-open UTF-8 byte range in the original bytes, and is bound to the exact source digest. Unsupported Markdown syntax is reported explicitly instead of being dropped.

A `semantic-v1` companion embeds a non-executing JSON provenance map in `template#sdd-provenance`. Version 1 fixes the source path and digest, unit definitions, many-to-many mappings to visible representation target IDs, strict-preservation targets, supplementary representations and their source units, and calculations with inputs, formula, and result. `scripts/sddlib/html_semantic.py` performs the static coverage and exact-preservation pass: it compares the compact unit set against a fresh scan by ID, kind, range, digest, and parent; requires every unit to map to a visible `main` target that is not hidden, aria-hidden, or template-only; and checks code, paths, identifiers, link destinations, glossary terms, Avoid entries, numbers, units, comparison operators, and restricted `sum` / `count` / `ratio` / `scale` calculations with explicit inputs and recomputed results. A passing result is labelled `assurance: static-only`; it does not prove semantic preservation. Receipts under `docs/sdd/html-evidence/` are JSON auxiliary artifacts, not a new Target kind. The canonical filename is `docs/sdd/html-evidence/<sha256 of the canonical Target-relative path as UTF-8 bytes>.json`; `canonical_receipt_path()` and `Target.receipt_relative` derive it. Their version 1 schema fixes the source and HTML digests, CSS / resource / policy fingerprints, settings / rubric / profile versions, generation and H2 references, verification results, and per-condition decisions with evidence references. These schemas reject unknown fields, unknown versions, duplicate IDs, missing references, and missing required fields. Structural receipt checks are not proof of meaning preservation or model accuracy.

### Static SVG figures

`scripts/sddlib/html_svg.py` checks every SVG in a companion against a fixed static allowlist. Script, event attributes, `foreignObject`, animation, `style` attributes and elements, hyperlinks, and external URLs are rejected. The allowlist covers static groups, markers, shapes, and text; document-specific CSS is not allowed, so figures use the shared `sdd-figure`, `sdd-figure-plot`, `sdd-figure-svg`, `sdd-figure-explanation`, `sdd-data-table`, and `sdd-evidence` classes. The total SVG element count per document is limited to 5,000; an over-limit companion fails with a request to simplify it and is never truncated.

A supplementary `diagram` or `graph` in `template#sdd-provenance` must target a visible `figure` with a non-empty `figcaption`, a visible text explanation, and a data table whose text repeats the diagram labels or the graph series, axes, units, and values. Diagram node and edge entries name the source units that support them. Graph series and axes name their evidence units and unit labels. Colour can decorate a figure but cannot be the only carrier of meaning; labels must be visible in the SVG text and repeated in the table. These are static structural checks: the validator does not render, lay out, or judge a figure.

## Install

Set the pack root for commands that run against a consuming repository:

```bash
export SDD_PACK_ROOT=/absolute/path/to/sdd
```

### Claude Code

To try the pack for one session, start Claude Code in the consuming repository:

```bash
claude --plugin-dir "$SDD_PACK_ROOT"
```

To keep it installed, add this checkout as a local marketplace and install the
plugin from it:

```bash
claude plugin marketplace add "$SDD_PACK_ROOT"
```

```bash
claude plugin install sdd@sdd
```

After it loads, skills are namespaced by the plugin name `sdd`. Invoke `/sdd:sdd-design` (and `/sdd:sdd-plan`, `/sdd:sdd-execute`, `/sdd:sdd-goal`, `/sdd:sdd-finish`, `/sdd:sdd-review-fix`, `/sdd:sdd-retro`).

The plugin's `hooks/hooks.json` registers everything below; no per-repository
hook setup is needed. The hooks run `python3` from `PATH`, which must be 3.11 or
newer. A hook that cannot start does not block the tool call, so run
`html-docs doctor` when in doubt.

| Hook | What it does |
|---|---|
| `adapters/claude/html_docs_hook.py` | HTML edit ordering for Target documents and the [pre-save check](#pre-save-check) on `Write`, `Edit`, and `MultiEdit` |
| `adapters/claude/html_worker_hook.py` | [HTML auto authoring](#html-auto-authoring), only where it is enabled: creates HTML after a Markdown edit and holds `git commit` for it |
| `adapters/claude/plan_check_hook.py` | [Plan Check](#plan-check), only where it is enabled |
| `adapters/claude/design_history_hook.py` | [Design History](#design-history), only where it is enabled |

The hooks deny or report; they never approve a tool call, so your permission
settings still apply. The HTML guard resolves each document against the Git
checkout that contains it, which covers linked worktrees. Claude Code's `Write`
has no `bootstrap_paths` argument, so for a missing or metadata-less companion of
an existing Target document the hook runs the bounded `bootstrap` check itself.

Without the plugin, merge the `hooks` object of
`adapters/claude/hooks.json.example` into the consuming repository's
`.claude/settings.json` and make the pack's `adapters/` and `scripts/` available
at the same paths in that repository. Use either the plugin or this
registration, not both.

HTML auto authoring also needs the pack's `assets/` at the same path. If you
merged an older copy of the example, add its two `html_worker_hook.py` entries:
`PreToolUse` on `Bash` with `timeout: 660`, and `PostToolUse` on
`Edit|Write|MultiEdit` with `asyncRewake: true` and `timeout: 900` (do not set
`async`). `html-docs doctor` does not check these two.

### Cursor

Install this repo as a local plugin, then reload:

```bash
mkdir -p ~/.cursor/plugins/local
ln -sfn "$(pwd)" ~/.cursor/plugins/local/sdd
```

Then Command Palette -> **Developer: Reload Window**. Invoke `/sdd-design` (and `/sdd-goal`, `/sdd-review-fix`, `/sdd-retro`). Cursor does not prefix the plugin name. If the skill is missing after reload, confirm `~/.cursor/plugins/local/sdd/.cursor-plugin/plugin.json` exists.

Enable the Cursor Agent edit hook explicitly with `adapters/cursor/hooks.json.example`. It registers `preToolUse`, `afterFileEdit`, and `stop` with `failClosed: true` and the project-root-relative `adapters/cursor/html_docs_hook.py` command.

### OpenCode

OpenCode V2 does not load a V1 plugin (a function that returns a hook object) as a
server plugin. Register the V2 wrapper `adapters/opencode/html_docs_v2_plugin.ts`,
which exposes the same policy through `tool.hook("execute.before")` and
`filesystem.changed`, and keeps the V1 module as the single policy translator.
A V2 module must default-export `{ id, setup }`.

```bash
mkdir -p .opencode/plugins/html_docs
cat > .opencode/plugins/html_docs/index.ts <<'EOF'
export { default } from "<pack-root>/adapters/opencode/html_docs_v2_plugin.ts"
EOF
```

Keep the wrapper's relative access to the pack's `scripts/html-docs` entrypoint
intact. A copy of the V1 module, or a `.ts` path listed directly in the `plugins`
array, silently enforces nothing.

The built-in OpenCode `write` tool has no `bootstrap_paths` argument. For a missing or metadata-less Target companion, the plugin invokes the bounded `bootstrap` check internally before the write, so no host-specific argument is required.

`html-docs doctor` still reports the V1 registration path for setup diagnosis. HTML host registrations are opt-in and are not installed automatically. The examples live under `adapters/`; copy or link the required adapter and registration into the consuming repository without changing the paths expected by `html-docs doctor`. The separate plan check below prepares its own registration after you opt in.

## Plan Check

At the start of `sdd-design` in OpenCode V2 or Claude Code, ask to **enable the
plan check** or **disable the plan check** in the opening request, or answer the
setup question before the interview. This is the only point at which the
selection changes. Unselected is disabled.

On OpenCode, enable prepares the current checkout and existing linked worktrees
without manual plugin registration. SDD prepares later worktrees created
through its isolation flow at creation, and Git-created worktrees at their first
SDD startup. A direct edit before this preparation is not protected.

On Claude Code, the plugin's hooks read the shared selection on each save, so
linked worktrees need no preparation. SDD passes `--host claude-code` to
`status`, `select`, and `prepare`, which writes no files into the checkout. An
OpenCode session in the same repository prepares its own entry at its next SDD
startup.

The choice and any legacy registrations live in `sdd-plan-check.json` in the
Git common directory and are shared across linked worktrees, not clones.
The generated `.opencode/plugins/sdd-plan-check/index.ts` is checkout-local
and excluded via Git's local `info/exclude`; don't force-add it. No global
configuration, existing registration, or Git hook is overwritten.
Disabling leaves the generated files in place but takes effect on the next
target write, even in an already-loaded worktree.

The statuses are **disabled**, **activation pending**, and **enabled**.
From the consuming checkout, inspect or repair without changing the choice (add
`--host claude-code` for Claude Code):

```bash
python3 -B <pack-root>/scripts/sdd-plan-check-state status --json
python3 -B <pack-root>/scripts/sdd-plan-check-state prepare
```

The CLI reports local preparation, not live activation. Resolve any reported
collision or ignore override without overwriting existing settings, then
retry `prepare`. Only a live confirmation in that checkout and session proves
the hook and validator:

- OpenCode: a successful `sdd_plan_check_status` call. If the tool is missing or
  fails, address its diagnostic and use `/reload` or reopen in the target
  checkout.
- Claude Code: the message the PreToolUse hook attaches to
  `python3 -B <pack-root>/scripts/sdd-plan-check-state confirm`. The command's
  own output is not a confirmation. Without the message, check that the plugin
  is enabled, then run `/reload-plugins` or restart.

Pending does not block design or spec saves, but `sdd-plan` does not save either
file of an in-scope plan until confirmation. Once active it saves the Markdown
with a guarded native tool (OpenCode `write` or `patch`, Claude Code `Write`);
it does not bypass a refusal.

On Claude Code the hook checks `Write`, `Edit`, and `MultiEdit` before they
save. An `Edit` whose result it cannot reproduce exactly is refused with a
request to use `Write`. Because you can change a proposed edit while approving
it, the saved plan is checked once more and a failure is reported to Claude.

For an individual spec approved before adoption with no acceptance contract,
review the exact Markdown bytes and explicitly confirm their SHA-256 before
registering the spec from the consuming checkout:

```bash
python3 -B <pack-root>/scripts/sdd-plan-check-state register-legacy \
  'docs/sdd/specs/<spec>.md' --confirm-sha256 '<reviewed-sha256>'
```

Only the matching path and bytes skip the condition-ID check. Keep manual
coverage review and the existing approval process. Do not modify old specs to
register them.

To check staged plan Markdown explicitly, regardless of the selection:

```bash
python3 -B <pack-root>/scripts/sdd-plan-check --staged
```

This reads plans and their referenced specs from the index, not unstaged
edits. It exits `0` for a pass or skip (see the diagnostic), `1` for invalid
documents, and `2` for an operational error. You can call it from CI or an
existing Git hook; no Git hook is installed. The save guards cover only changed
plan Markdown via OpenCode `write` or `patch` and Claude Code `Write`, `Edit`, or
`MultiEdit`, not deletion-only edits, specs saved alone, shell writes, external
editors, MCP or other tools, or other hosts. The check verifies structure and ID coverage, not the quality of verification,
approval of the spec, or completion of a Task.

## Design History

`sdd-design` can check a proposed spec against what the person actually answered
in earlier design interviews in the same checkout. Recording is local, opt-in,
and available on OpenCode V2 and Claude Code.

### What is recorded

For a design question the plugin presented (OpenCode), or an `AskUserQuestion`
call marked as a design question (Claude Code), it records the question text, its
header, the options in presentation order, and the selected value or free-text
answer. Answered, cancelled, unanswered, held, and corrected are distinct
states; a correction is a new revision, and the original answer is never
rewritten. Each pair keeps its source: `opencode.form.created`,
`opencode.form.replied`, `opencode.form.cancelled`, `opencode.plugin`,
`claude.question.asked`, `claude.question.replied`, `claude.question.cancelled`,
`claude.plugin`, or an explicit import marked `design-history.import`.

It does not record attachments, credentials, tool output, session transcripts,
or any form the plugin did not present, and it sends nothing to an external
service. A pair containing a credential is not stored; only the omission is
reported.

Storage is `<checkout>/.sdd/design-history.sqlite3`, plus any SQLite
`-wal`, `-shm`, or `-journal` sidecars that exist beside it. Keep `.sdd/`
Git-ignored and untracked: the store refuses to create a database whose path is
not ignored, and it refuses a tracked database or tracked sidecar.

Git exclusion is not access control. Anyone who can read the checkout can read
the database, so never put a secret in a design question. Cursor recording,
other worktrees, machines, or repositories, team sharing, external semantic
search, and full session capture are out of scope.

### Enable it on Claude Code

Recording is opt-in per checkout. Verified on Claude Code `2.1.326`. With the
pack installed, run this from the consuming checkout, with `.sdd/` Git-ignored:

```bash
python3 "$SDD_PACK_ROOT/scripts/design-history" enable --host claude-code
```

`disable --host claude-code` turns it off and keeps what was recorded. The
setting lives in the checkout's Git directory, so it is never committed or
cloned, and each linked worktree opts in on its own. `status` reports it as
`claudeCode.enabled`.

A design question is an `AskUserQuestion` call with
`metadata: {"source": "sdd-design:<case>"}`; `sdd-design` sets it. Unmarked
questions are never recorded. The hook records what Claude Code returns, so the
model does not transcribe answers, and it refuses a marked question that arrives
with answers already filled in.

| What happened | Recorded as |
|---|---|
| An option chosen or free text typed | `answered` |
| Notes or a reply without choosing, or a request for more questions | `held` |
| Idle timeout, or a question left blank | `unanswered` |
| Declined or interrupted | `cancelled`, when the turn ends, at your next prompt, or when the session ends |

Claude Code reports each recording, or why it did not happen, back to Claude.

### Enable it on OpenCode

Recording is opt-in per repository. Verified on OpenCode `v2.2.7`.

1. Link, do not copy, `adapters/opencode/design_history_plugin.ts` into
   `.opencode/plugins/` so the module keeps the pack's `scripts/design-history`
   two directories above it:

   ```bash
   mkdir -p .opencode/plugins
   ln -sfn "$SDD_PACK_ROOT/adapters/opencode/design_history_plugin.ts" \
     .opencode/plugins/design_history_plugin.ts
   ```

   OpenCode auto-discovers direct `.ts` children of `.opencode/plugins/`, so no
   config key is needed. A copied module resolves `../../scripts/design-history`
   inside the consuming repository and cannot write history; it logs
   `recording is not active` with the missing path. If a link is not usable,
   copy the module and set `SDD_DESIGN_HISTORY_CLI` to the pack's executable.

2. Allow the agent to use the host `question` tool:

   ```json
   {
     "permission": { "question": "allow" }
   }
   ```

   Without it the form is never shown, and the plugin reports a host refusal,
   not a person declining to answer.

3. The module default-exports `{ id, setup }`. A module that default-exports a
   V1 `(input) => hooks` function, or exports only named bindings, fails to load
   with `Plugin must export a default definition with an id and an effect or
   setup function`, and records nothing.

An explicit project entry uses the `plugins` array in `opencode.json`. Each entry
must name a **directory**, not a file; a `.ts` file path is refused at load:

```text
WARN configured plugin path must be a directory
  target=.opencode/plugins/design_history_plugin.ts
```

The directory is loaded through its `index.ts`. A `main` field does not replace
`index.ts`. Whether a `package.json` is needed depends on where the directory
is: inside `.opencode/plugins/` the host already treats it as local and a bare
`index.ts` directory loads; elsewhere, including `.opencode/design_history/`,
loading fails with `Could not read package.json` unless the directory has one.

```json
{
  "plugins": [".opencode/design_history"],
  "permission": { "question": "allow" }
}
```

```bash
# .opencode/design_history/package.json
{ "name": "sdd-design-history", "version": "1.0.0", "type": "module", "main": "index.ts" }
```

```ts
// .opencode/design_history/index.ts
export { default } from "../../adapters/opencode/design_history_plugin.ts"
```

Auto-discovery under `.opencode/plugins/` needs no entry at all and is the
simplest setup, so prefer it unless an explicit entry is required. The older
`plugin` key also loads such a directory on this build, but `plugins` is the
documented key; use one or the other, not both.

Verify with `./scripts/design-history status`: `recorder.status` should be
`active` after the host loads the plugin, and `git.ignored` must be `true`.
`status` reports the store, the Git precheck, and the latest recorder state; it
never writes.

The plugin presents design questions through the registered `design_question`
tool and writes with `python3 <pack-root>/scripts/design-history record`. Set
`SDD_PYTHON` only when `python3` is not the interpreter to use.

### Search

```bash
./scripts/design-history search --case checkout-cancel
./scripts/design-history search --case checkout-cancel --query 削除
./scripts/design-history search --case checkout-cancel --question-id checkout-cancel.q1
```

Search is read-only and never creates the database. It prints one JSON object
with `status`, `detail`, `database`, `recorder`, `filters`, `results`, and
`omissions`. `--query` matches the question text, options, and answer,
including Japanese; `--state`, `--source`, and `--limit` narrow further.

Branch on `status`, never on an empty `results`:

| Exit | `status` | Meaning |
|---|---|---|
| 0 | `ok` | Matching pairs were found. |
| 3 | `no-matches` | The recorder is fine; nothing matched this filter. |
| 4 | `no-database` | Recording never ran in this checkout. |
| 5 | `recording-unavailable` | The recorder is stopped or failed; an empty result is not silence. |
| 5 | `unavailable` | The database exists but cannot be read. |
| 2 | `invalid` | The request or a filter is wrong. |

`design-history status`, `record`, and `import-confirm` exit `6` when the Git
precheck refuses the database path; the response carries `status: refused`, a
`reason`, and the ignore guidance. `import-preview` and `search` never write, so
they report their own status instead of refusing. Exit `5` from `search` is not
the same as exit `3`: only `3` means the recorder is healthy and the interview
had no matching answer.

### Import past logs

Import is two explicit steps over one named file:

```bash
./scripts/design-history import-preview --log past-interview.json --case checkout-cancel
./scripts/design-history import-confirm --log past-interview.json --case checkout-cancel
```

`import-preview` reads the log and the database only. It lists the pairs it
would import and a machine-readable reason for every excluded pair, and writes
nothing. `import-confirm` re-reads the same file and is the only command that
saves an import; a preview is not consent. Name the log and the design case
yourself: the tool never scans directories, and a typo files the pairs under the
wrong case.

Only the JSON `design-history-import` version 1 format is supported. A chat
transcript is refused rather than guessed at, and an answer must be exactly one
listed option or the pair must list no options. The source file is opened
read-only and verified unchanged. `./scripts/design-history --help` documents
the format and every exclusion reason.

Imported pairs are evidence of what that past interview recorded, with the same
standing as live pairs. They are not an approved specification.

### Recovery

- `status: no-database` (exit 4): recording never ran here. On OpenCode, enable
  the plugin and the `question` permission, then start a new session; on Claude
  Code, enable recording for this checkout. Earlier
  conversations are not captured retroactively; import a named log if one
  exists.
- `status: recording-unavailable` (exit 5): the recorder stopped or failed.
  `./scripts/design-history status` reports the store, the Git precheck, and the
  latest recorder state. Fix the reported cause and re-ask in a new session.
- Host refusal: the form was never shown. Allow `question` for the agent and
  re-ask. This is not a cancelled answer.
- Lost event or failed write: the plugin says the answer was not recorded. Do
  not rely on that answer; re-ask.
- Git refusal (exit 6): add `.sdd/` to `.gitignore`, untrack any committed
  database, and retry. `./scripts/design-history git-check` reports the
  precheck without writing.

When a required answer cannot be obtained while recording is enabled,
`sdd-design` stops the dependent document save, names what is missing, and
states how to recover. It does not back-fill the answer later.

## HTML Auto Authoring

On Claude Code, a repository can have a separate Claude write the HTML companions, so that the main session edits only Markdown. It is off by default, and it changes nothing for Cursor or OpenCode.

Run these from the consuming repository:

```bash
python3 "$SDD_PACK_ROOT/scripts/html-docs" auto enable
python3 "$SDD_PACK_ROOT/scripts/html-docs" auto status
python3 "$SDD_PACK_ROOT/scripts/html-docs" auto disable
```

A person makes this choice; the skills tell the agent to run `enable` or `disable` only when asked. The setting lives in the Git common directory, so worktrees share it and it is never committed. `status` reports `enabled`, `disabled`, or `unreadable`. While it is unreadable, no HTML is created, and HTML edits and commits of Target documents are stopped until you repair the file it names.

### What it sends and what it costs

The text of each Target document is sent to separate Claude calls: `sonnet` writes the page and `haiku` checks it (change them with `auto enable --author-model NAME --checker-model NAME`). They need `claude` on `PATH`, use your session's sign-in, and run without tools, hooks, skills, MCP servers, or `CLAUDE.md`; only the pack's script saves the result.

Each attempt costs money or, on a subscription, part of your usage allowance. Amounts are list-price estimates. Measured at design time, writing took about 0.16 USD and 56 s for an 18,250-byte document and 0.29 USD and 104 s for the longest one (39,800 bytes); the check added about 0.01 USD. One creation of a document makes at most three attempts, each with its check, and stops at 10 minutes or a hard limit of 2 USD. Each run is logged in `.sdd/html-worker/runs.jsonl`, which Git ignores.

### Items the check leaves out

Haiku sometimes answers without confirming every item of the source. When it reports no problem, only the items it left out are asked about again, for the same page; a reply that cannot be used has all the items of that call asked again. A page is asked about at most three times (the first check and at most two re-asks). If items are still unconfirmed then, creation fails with `check-incomplete` and no HTML is saved. A problem found by any ask makes the page be written again, and the new page is checked from the start. Re-asks count toward the 10 minutes and the 2 USD.

### What is kept from each creation

Each run's line in `runs.jsonl` has `recheckCalls`, the checker calls that were re-asks (`checkerCalls` includes them), and `uncheckedItems`, the item numbers of the last page checked that were never confirmed.

`.sdd/html-worker/details/<run>/`, named like the `run` value in `runs.jsonl`, holds what that creation received and produced, in files numbered in the order they were written: the author's replies, the draft pages, the problems found by the script's own checks, and for every check the item numbers asked, the checker's replies, and the numbers left out. A failed or interrupted run keeps what it had. Command lines and environment variables are not recorded.

These files contain text of your documents. They stay on your machine: Git ignores them and the worker sends them nowhere. Only the 20 most recent finished creations are kept per checkout; older ones are deleted, and a creation that is still running is neither counted nor deleted. If a record cannot be written, the creation goes on as usual.

### After an edit

A `Write`, `Edit`, or `MultiEdit` of a Target Markdown file starts the creation. It waits 20 seconds first, so a series of edits is built once. In interactive and streaming sessions the main AI carries on meanwhile; in one-shot `claude -p` it waits in that edit until the HTML is finished. (The interactive screen was not measured; this comes from reading Claude Code's code.)

Claude then confirms the page with `html-docs check --paths <name>.md <name>.html`. Run by Claude Code in an enabled repository, this waits for the page, or creates it if it is missing or out of date (after a shell edit, say). In a terminal, OpenCode, Cursor, or CI the same command only checks. `check --staged` and `check --base` never call a model. Claude's `Write`, `Edit`, and `MultiEdit` of a Target HTML file are refused.

The page uses the `authored-v1` contract: it may put the main points first, regroup and rephrase, and draw flow diagrams, but it has to cover every item of the source and keep code, numbers, IDs, and link targets as written. Existing pages are not rebuilt while they match their Markdown.

### At commit

When Claude runs `git commit`, a hook waits up to 10 minutes for the HTML of changed Target documents. It lets the commit through only if the index holds each changed Target Markdown file with its current HTML; otherwise it says what to run, such as `git add`. It never changes the index. When Target documents have changed, `git add` and `git commit` must be two commands: a chained command, `-a`, or paths are refused. A commit that includes no Target document change is not delayed. Your own commits in a terminal are not held; the [pre-commit gate](#git-and-ci) still rejects stale HTML there.

### When creation fails

The existing HTML, if any, is left as it was. Claude receives the reason, the remaining problems, and the command to try again, and is told not to write the HTML itself. That document cannot be committed until it has current HTML; other work can go on.

```bash
python3 "$SDD_PACK_ROOT/scripts/html-docs" author docs/sdd/specs/<name>.md
```

The same content is not retried automatically: run `author`, or change the Markdown. This also applies when creation was attempted somewhere without network access, such as a sandboxed command. `author` works on any host in an enabled repository, and rebuilds one page even if it is current.

### Limits

- The Haiku check reduces mistakes but can miss them. It runs only when a page is created. The pre-commit check and CI look at the page itself, not at meaning, and cannot show that a page passed the Haiku check.
- A commit that changes only a companion is rejected by the pre-commit check, CI, and therefore the hook. A page rebuilt with `author` without a Markdown change cannot be committed alone, and neither can a first page for Markdown that is already committed. Commit it together with a change to that Markdown.
- The commit hook cannot see commits made by scripts, shell aliases, or `merge`, `rebase`, `cherry-pick`, and similar commands.

### Older stylesheets

An existing `docs/sdd/assets/sdd.css` is never overwritten. With an older one, the new blocks are unstyled and figures are stretched until you replace it; `auto enable` warns when it differs from the pack's. Copying the pack's file over it loses your local changes, and `semantic-v1` receipts, which record the stylesheet, have to be renewed.

```bash
cp "$SDD_PACK_ROOT/assets/sdd.css" docs/sdd/assets/sdd.css
```

## Authoring Workflow

This is the workflow while [HTML auto authoring](#html-auto-authoring) is disabled, which is the default, and on hosts other than Claude Code.

1. Edit the Canonical Markdown in one native file-edit operation.
2. After that edit succeeds, run `prepare` from the consuming repository as a single command, then use its `meta` element (the digest of the exact Markdown bytes) and heading ids in the separately authored adjacent HTML companion. Never edit the Markdown and its companion in one tool call or patch.
3. Preserve the source facts and order. Add only permitted presentation, metadata, labels, navigation, and semantic wrappers. Do not summarize, omit, invent, reorder, or trust raw HTML from Markdown.
4. Validate the pair from the consuming repository:

```bash
python3 "$SDD_PACK_ROOT/scripts/html-docs" check --paths CONTEXT.md CONTEXT.html
```

Use the corresponding Markdown and HTML paths for ADRs, specs, and plans.

```bash
python3 "$SDD_PACK_ROOT/scripts/html-docs" prepare docs/sdd/specs/<name>.md
```

`prepare` prints JSON with `companion` (the HTML path), `meta` (the digest element for the HTML head), `headings` (each with `level`, `text`, and the `id` the validator requires; `text` is plain, so HTML-escape it), and `stylesheet` (`path`, and `placed`: whether this run copied it). It copies `docs/sdd/assets/sdd.css` only when the file is missing and writes nothing else. A path that is not a Target Markdown document, or a missing source, exits 2.

### Pre-save check

On Claude Code, the `PreToolUse` hook checks a companion before `Write`, `Edit`, or `MultiEdit` saves it. A save whose digest matches the current Markdown but fails validation is denied, as is one with missing, malformed, or duplicated digest metadata. A validation denial lists every error, the current digest, the required heading ids, and the `prepare` command. Edits that leave an outdated digest pass, so update the digest last. A companion that is already current and valid still rejects HTML-only edits. Where [HTML auto authoring](#html-auto-authoring) is enabled, every such save of a Target HTML file is refused instead. OpenCode and Cursor have no pre-save check: there, save the current digest only with complete HTML.

`html-docs edit-check` is the host-facing permission command; it accepts JSON on stdin and returns JSON with `decision`, `message`, `paths`, and expected digest fields. The common policy owns target resolution, digest, document, security, and freshness decisions; adapters only translate host events.

The normal Edit-order guarantee is Markdown first, then a separate HTML operation. HTML-only changes are rejected. Multiple Markdown edits may happen before one HTML update, but the companion must use the final digest. A Markdown edit after an HTML update makes that companion stale again. Shared CSS edits do not change the Markdown or HTML digest.

## Bootstrap

For an existing Target document whose companion is missing or lacks digest metadata, request bounded HTML bootstrap explicitly:

```bash
python3 "$SDD_PACK_ROOT/scripts/html-docs" bootstrap CONTEXT.md
```

Pass only the requested existing Target Markdown paths. HTML bootstrap reports current expected digests and grants bounded permission; it does not create HTML. Author every companion in a separate operation, then validate it with `html-docs check`. HTML auto authoring needs no bootstrap. Normal mode never treats a missing companion as permission to write HTML.

## Doctor

Run this from the consuming repository after explicitly enabling Cursor, Claude Code, and OpenCode:

```bash
python3 "$SDD_PACK_ROOT/scripts/html-docs" doctor
```

For Claude Code it reads `.claude/settings.local.json`,
`.claude/settings.json`, the pack's `hooks/hooks.json`, and an `sdd@...` entry
under `enabledPlugins` in the project or user settings. A plugin loaded only with
`--plugin-dir` leaves no record to read.

The result reports one registration for each host. Missing, disabled, unreadable, or incompatible registrations are setup violations and return a non-zero result; `doctor` never writes configuration. A configured fixture repository should report enabled registrations at `.cursor/hooks.json`, one of the Claude Code locations above, and `.opencode/plugins/html_docs_plugin.ts`.

## Host API

`html-docs host-api` exposes a version 1 stdin/stdout JSON protocol for hosts that validate authored candidates as if they were at their official paths. It reads one JSON request from stdin and writes one JSON envelope to stdout. The document root is the caller's current working directory. All content is supplied in memory as standard base64 bytes keyed by canonical repository-relative POSIX paths; the API never reads supplied candidate HTML from disk and never writes files or creates HTML.

Operations:

- `capabilities` returns the protocol and policy versions, limits, stage semantics, and the no-write / no-bootstrap contract.
- `discover` resolves supplied paths to Target source and companion pairs.
- `source-units` returns the version 1 source index and scanner-derived strict requirements for supplied Markdown bytes.
- `candidate-check` runs the common static validator for a Target pair. `stage: "structural"` performs static checks only and is never a final pass; it rejects a receipt. `stage: "final"` also requires a supplied receipt under `docs/sdd/html-evidence/` and binds the receipt's source, HTML, CSS, resource, policy, verification, and condition fields to the supplied input digests. A final receipt requires a `semantic-v1` companion.

Requests carry `version: 1`, `operation`, an optional `timeout_ms`, and an `inputs` object mapping relative paths to base64 bytes. `candidate-check` also carries `path`, `stage`, and, for final, `receipt`. Responses are `{"ok":true,"version":1,"operation":...,"root":...,"result":{...}}` or `{"ok":false,...,"error":{"code":...,"message":...}}`. Protocol and input failures exit `2` with a diagnostic on stderr. A static or binding denial has `ok: true`, `result.decision: "deny"`, and exit `1`; any non-zero exit also writes a one-line diagnostic to stderr. Markdown sources are limited to 2 MiB, candidate HTML to 8 MiB, and each input to 16 MiB within a 64 MiB request.

Error codes are stable machine-readable names, including `path-escape`, `path-invalid`, `unsupported-version`, `unsupported-schema`, `invalid-json`, `invalid-base64`, `invalid-encoding`, `missing-field`, `missing-input`, `input-too-large`, `too-many-inputs`, `too-many-paths`, `invalid-timeout`, `timeout`, `duplicate-input`, `not-target`, `invalid-stage`, `invalid-receipt-path`, `receipt-invalid-json`, `receipt-schema`, `unknown-field`, and `unknown-operation`. Errors include the affected path or details when they are known.

The API does not bootstrap, render, assess meaning, call a model, or decide publication. Bootstrap remains the explicit `html-docs bootstrap` operation. The receipt path is supplied by the caller; `sddlib.html_policy.canonical_receipt_path()` (or `Target.receipt_relative`) derives the canonical filename that Git and CI require. `capabilities` reports a policy version and a fingerprint over the static policy modules so a host can refuse a mismatched checkout.

## Host-delegated HTML (herness)

The standard authoring flow above is unchanged for Cursor, Claude Code, and OpenCode. The pack also defines one opt-in, host-delegated capability for herness in `adapters/herness/integration.json` (schema `sdd-herness-integration`, version `1`, revision `1`). It is an integration definition, not a fourth edit hook.

When the trusted herness host supplies a valid version 1 `herness-sdd-host-contract` from its approved H3 configuration registry, the host owns unsynced-state observation, companion authoring dispatch, explicit bootstrap recording, and calls to the common static validation commands. In that state the parent agent must not author companion HTML or ask the parent model to dispatch an HTML worker. The contract must cite the integration definition revision, an H3 configuration approval for the project, its settings version and approved Target set with explicit automatic companion approval, the current pack policy version and fingerprint, the version 1 host API, and host-attested `html_worker` and `authoring_dispatch` capabilities.

An environment variable, a Markdown or HTML declaration, a receipt, a `RequestActor` or `OwnerKind` marker, or a model request is never human approval. The definition declares the contract but does not implement or enable the herness HtmlWorker; later herness phases must provide the real worker. A pack without the definition, and any contract that is absent, stale, uses an unapproved approval source or actor, or omits a required capability, is explicitly `unavailable`. It never falls back to parent-authored HTML or to another host's behavior. Other hosts keep their standard strict authoring, explicit bootstrap, and `html-docs doctor` behavior.

Inspect the definition, or pipe a contract the host obtained from its trusted registry:

```bash
python3 "$SDD_PACK_ROOT/adapters/herness/integration.py" definition
python3 "$SDD_PACK_ROOT/adapters/herness/integration.py" status
```

`status` reads one JSON contract on stdin and returns a versioned `available` / `state` / `code` result. It exits `0` only when active, `1` when unavailable, and `2` for malformed input or usage. It does not read environment variables, the worktree, receipts, or host hooks. See `adapters/herness/README.md` for the contract shape and codes.

## Git And CI

Install the local HTML freshness gate without silently replacing an existing pre-commit hook:

```bash
git_dir=$(git rev-parse --git-dir)
if [ -e "$git_dir/hooks/pre-commit" ]; then
  mv "$git_dir/hooks/pre-commit" "$git_dir/hooks/pre-commit.sdd-existing"
fi
ln -sfn "$SDD_PACK_ROOT/scripts/sdd-html-pre-commit" "$git_dir/hooks/pre-commit"
```

Keep `SDD_PACK_ROOT` available in the environment used by Git. The versioned wrapper runs `html-docs check --staged` first, then invokes `SDD_PRE_COMMIT_DELEGATE` or `$GIT_DIR/hooks/pre-commit.sdd-existing` with its arguments. Existing pre-commit hooks are preserved; the wrapper does not delete or edit them.

Provider-neutral CI runs from the checkout tree with `BASE_REF` set to the PR base commit or branch:

```bash
python3 "$SDD_PACK_ROOT/scripts/html-docs" check --base "$BASE_REF"
```

### Semantic receipt gate

`html-docs check` requires a version 1 receipt for every `semantic-v1` companion in the checked tree. The receipt must bind the exact source and HTML bytes, every CSS and resource fingerprint, the shared stylesheet, the canonical policy version and digest, and the recorded settings / rubric / profile identities. All verification checks must pass and all four conditions must be `met`. When a receipt or its artifacts change, the receipt must name a new generation whose parent is the previous generation; this distinguishes a re-evaluation from an edited copy. A legitimate same-source re-evaluation may change only the HTML when it stages the new receipt and generation. Strict companions keep the existing Markdown-before-HTML rule: an HTML-only change is still denied.

`check --staged` reads the Git index for source, companion, receipt, CSS, and resource bytes and never substitutes the worktree. A receipt that exists only in the worktree, a partially staged pair, a missing canonical receipt, an unknown receipt version, or any digest or fingerprint mismatch is denied. `--base` reads the checkout tree and compares the new receipt against the receipt at the merge base. Moving a Target pair requires a receipt at the new canonical path; old receipts may remain orphaned, but an orphaned HTML companion is not an exemption from the strict delete contract.

Receipt binding is static-only. CI does not call a model or network service, does not authenticate the receipt, and does not re-evaluate meaning, image quality, H2 approval, or the truth of the recorded profile and rubric identities. A recorded profile or rubric change must also change the settings version, which is the approval identity H3 bundles those choices under. H3 must compare repository receipts with its own saved evaluation and approvals. Trusted callers can pass `expected_versions` to `check_freshness()` or `bind_receipt()` when they have the approved identities.

CI must not start a host application or subagent, call a network service, or use `gh`. A failed local hook does not make CI pass, and a failed CI check prevents merge until every affected Target pair is corrected. Deletion or movement is valid only when Markdown and its companion move or delete together.

Host hooks provide best-effort edit ordering only. Shell, MCP, manual, and hook-disabled writes are outside direct ordering control and are caught by the Git / CI gate when they affect a commit; they are not forcibly ordered.

### Releasing this pack

These two GitHub Actions workflows are for this repository only; they are separate from the provider-neutral CI above.

- `version-check.yml` fails a pull request to `main` unless `version` is higher than on `main` or only documents changed. Raise it in both `.claude-plugin/plugin.json` and `.cursor-plugin/plugin.json`; the two must match and use `X.Y.Z`.
- Documents are `docs/` except `docs/formats/` (skills read those templates), `README.md` files outside `skills/`, and the `.md`, `.html`, and `LICENSE*` files at the repository root.
- `release.yml` runs on every push to `main`, including merges. It tags the pushed commit `v<version>` and creates a GitHub release with generated notes. If that version is already tagged on another commit, no release is created: the workflow succeeds when only documents changed since that tag and fails otherwise.

To run the same check locally:

```bash
python3 scripts/plugin-version --base origin/main
```

## Pipeline

sdd-design -> sdd-plan -> sdd-execute -> sdd-finish

Bounded work can be implemented in this session without a spec or plan. It still asks once whether to create a worktree. TDD is a method chosen by the behavior change and regression risk, not a gate in bounded work or in execute.

`sdd-execute` implements the plan one Task at a time. On Claude Code the main session implements the Tasks itself; it uses a subagent only for a large investigation. After the conversation has been automatically compacted, the main session keeps implementing: it reads the skill, the ledger, the Git history and uncommitted changes, the Task's brief, and the spec again, and continues where it stopped. On Cursor and OpenCode it dispatches one isolated subagent per plan Task. On every host the controller judges the Task complete from its deliverables and verification evidence, reuses evidence that still covers the final state, and starts the next Task. There is no implementer/reviewer loop and no automatic review gate; review happens when the human asks.

On Claude Code, after every Task is complete and before `sdd-finish`, a new subagent that implemented none of the plan checks the finished work against the approved spec, once per plan and without changing any file. The main session judges each finding: it fixes and commits what the approved spec covers, asks the human when a fix would change the approved documents, and leaves incorrect findings and preferences alone. It then tells the human what was found and done. The check can miss mistakes and does not replace a review. Its fix commits come after the last Task's recorded range, so stacked PRs (finish option 4) do not contain them. Cursor and OpenCode do not run this check. The comparison behind these choices is in [docs/evaluations/execution-modes.md](docs/evaluations/execution-modes.md).

The human specifies which approved plan to execute. Execution and finish leave the approved spec and plan, including their HTML companions, unchanged. If a new design request can wait, report it for the next spec after completion and keep verifying against the current plan. If the approved work cannot proceed (for example, permission for required verification is withdrawn), stop without marking the Task complete. If the implementation violates the spec, correct it under the current contract instead of deferring the violation. Do not look up or switch to a replacement plan automatically, rewrite recorded Task ranges, or move their completion records to a new plan.

`sdd-finish` needs full-suite evidence that covers the final state. Reuse a valid record when it covers that state; otherwise run the suite.

`sdd-goal` is the portable analog of Claude Code `/goal`: set a decidable completion condition and keep working until it holds. On Cursor invoke `/sdd-goal`. On Claude Code, native `/goal` still provides the overlay; `/sdd:sdd-goal` is the same work loop, and uses `sdd-execute` when the condition is a plan.

After stacked PRs exist, GitHub review fixes use `sdd-review-fix` (existing `sdd-stack/task-N` only). Land from the bottom on GitHub.

| Skill | When |
|---|---|
| sdd-review-fix | GitHub review on an open stacked PR after finish option 4 |
| sdd-retro | A failure of the agent or this pack: offered at the end of a plan on Claude Code, or whenever you ask |

### Learning from failures

`sdd-retro` turns a failure of the agent or of this pack into an eval case, an automatic check, or a skill fix. Ordinary bugs in your product are not its subject.

- **How it starts.** On Claude Code, after the last Task and the independent check and before `sdd-finish`, the agent shows up to three candidates from the run's records and asks once whether to look back on them. With no candidate it asks nothing; while a goal is active it lists them in the final report instead. On any host you can name a failure at any time.
- **In another project.** The agent writes a note in general terms, without the project name, code, file names, or quotes from the conversation. It shows you the whole note and creates a **public** Issue in `ninjin-sirisiri/sdd` only after you approve. If it cannot create the Issue, it leaves the note in the chat.
- **In this repository.** Ask for an Issue by number, or name a failure. The agent proposes where the fix goes, what would change, and how to check it, and edits only after you approve. Evals that run an AI still need a separate request with a maximum cost. Results go to `docs/evaluations/failure-retrospectives.md`.

## Judgment And Handoff

Confirm with the human only for unagreed user-facing behavior, permissions and safety, destructive operations, external side effects beyond an existing authorization, and costly or irreversible changes. Investigate repository facts before asking. Within the agreed spec and constraints, decide reversible implementation details such as naming, internal structure, component-local state, and the order of investigation, implementation, and tests. Record only the assumptions that affect later work.

A supporting skill supplies a method. It does not override the agreed spec, the constraints, or the calling skill's execution contract, and it does not add its own mandatory TDD rule, review gate, or global stop condition.

### One goal, multiple specs

When work needs multiple specs, including separate backend and frontend phases,
`sdd-design` first saves
`docs/sdd/specs/YYYY-MM-DD-<topic>-roadmap.md` and its HTML
companion, validates the pair, and waits for human approval before detailed
individual design. The Spec roadmap records the overall goal and completion
criteria, each spec's scope and completion criteria, dependencies and design
order, contract ownership, important unresolved items, and the next spec to
design. It is not a detailed design, implementation plan, or calendar.

After approval, design the selected individual spec through the normal flow.
Roadmap approval does not approve that spec or authorize implementation. Later
design sessions read and reference the roadmap, add actual spec paths as they
become available, and update changed boundaries or dependencies. Important
changes to the agreed split or ordering need confirmation; adding links does
not. Shared-contract details remain in their owning canonical spec, not in a
second shared-spec document. `sdd-plan` accepts an approved individual spec,
never the roadmap alone. Single-spec work and bounded changes do not require
a roadmap.

### Backend shared contract to a separate frontend session

1. In the backend design, identify the contract a later phase will consume and record it in the backend spec: expected user operations and results, the API or data meaning the later phase depends on, permissions, state changes, error behavior, and settled versus undecided items. Ask about shared-contract decisions that block dependent work before implementing against them. For example, list ordering, pagination, and whether a delete can be cancelled or undone belong before the backend work that depends on them.
2. During backend implementation, follow the approved shared contract. Record new requests that can wait for the next spec; do not edit the canonical backend spec or its plan as part of the handoff. If the backend cannot proceed under the approved contract, stop and surface what prevents completion. A change in meaning belongs in a new spec and plan, not in the old documents.
3. Start the frontend design in a separate session. Read the canonical backend spec plus the implementation and tests it names. Reference the spec path and the dependent scope in the frontend spec; do not create a second authority. Do not re-ask facts that the spec, code, or tests already settle. Confirm only important unresolved items, contradictions, or new requirements, with their impact.

### UI-only change

A UI-only change does not need a fictional backend spec or a new dependency. When the change has no later phase, keep placement, colors, component-local state, and similar choices inside the agreed constraints. Decide them in the frontend design or implementation, record only assumptions that affect later work, and do not add an approval round for each local choice. If a local choice would change a shared contract, treat it as a contract change instead.

## Supporting Superpowers skills

This pack vendors skills used during implementation, adopted from Superpowers 6.3.0 and changed for this pack. Upstream changes up to 7.1.0 were reviewed and only selected fixes were applied; the pack does not ship Superpowers 7.1.0 ([what was adopted and why](docs/evaluations/superpowers-skills-update.md)). You do not need the Superpowers plugin. Pipeline work still uses sdd-* (not brainstorming / writing-plans / executing-plans / subagent-driven-development / finishing-a-development-branch).

| Skill | When |
|---|---|
| test-driven-development | Chosen by behavior and regression risk; optional in bounded work and execute |
| systematic-debugging | Bugs, test failures, unexpected behavior |
| verification-before-completion | Before a completion claim or sdd-finish; evidence must cover the final state |
| using-git-worktrees | Isolate: optional before implementation; if creation fails, ask for another mechanism or explicit in-place permission. Attach: existing `sdd-stack/task-N` from sdd-review-fix (`-b` forbidden) |
| requesting-code-review | Reviews the human asked for (not an execute or finish gate) |
| receiving-code-review | Acting on review feedback |
| dispatching-parallel-agents | Independent investigations (not plan implementers) |

## Manual Check

1. In a throwaway git repo, invoke sdd-design, answer one glossary question, author `CONTEXT.md` and its adjacent `CONTEXT.html` separately, and run `html-docs check`.
2. On Cursor, confirm `/sdd-design` and `/sdd-goal` are visible and that `test-driven-development` / `systematic-debugging` are visible. On Claude Code, confirm `/sdd:sdd-design`, `/sdd:sdd-goal`, and the same supporting skills.
3. `python3 scripts/stack-prs --help` shows `--dry-run` and exits 0.
4. After stacked PRs exist, `/sdd-review-fix` (Claude Code: `/sdd:sdd-review-fix`) is visible. Confirm the skill forbids `-b`, `gh pr merge`, and `stack-prs` re-run.
