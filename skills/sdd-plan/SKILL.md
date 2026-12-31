---
name: sdd-plan
description: Turn an approved architectural spec into a task plan with Markdown and HTML. Use after sdd-design when a spec file exists.
---

# SDD Plan

Announce: "I'm using sdd-plan."

Do not invoke Superpowers writing-plans. Input is the spec path. Do not start from a chat-only bounded design.

On entry, follow the startup step in
`<pack-root>/skills/sdd/references/plan-check.md` in the consuming checkout.
Never ask for or change the selection from planning.

The input must be an approved individual architectural spec. A Spec roadmap,
even though it lives in `docs/sdd/specs/`, is not that spec and cannot authorize
an implementation plan. If only a roadmap exists, return to sdd-design for the
selected individual spec rather than planning the entire roadmap.

Keep approved source documents and existing saved plans unchanged. If the spec
is correct but a saved plan is deficient, write a new plan at a different path,
with a new HTML companion and the same `**Spec:**` path. If a change would alter
the approved spec's meaning, return to sdd-design for a new approved spec that
identifies what it replaces and restates the requirements that still apply.
Plan from that new spec in a new file; do not retrofit the old documents.

If the spec's text and its Quint say different things, stop, show both to the
human, and ask which is right. Never prefer either one by default. Do not edit
the approved spec; correcting it takes a new spec from sdd-design.

## Header (required, in this order)

```markdown
# [Feature] Implementation Plan

**Goal:** [one sentence]

**Architecture:** [two or three sentences]

**Tech Stack:** [key tools]

**Spec:** [path to the spec]

## Global Constraints

[Copy exact values and wording from the spec, one line each]
```

Then file structure, then tasks.

## Tasks

Each task is the smallest unit a subagent can finish and the controller can mark complete. Fold scaffolding into the task that needs it. Heading format is exactly:

```markdown
## Task N: <title>
```

Example: `## Task 1: Render docs script`

Steps inside a task are not PR units. Task N is the stacked-PR boundary.

Assume the implementer is skilled but does not know this repo. No TBD, no "similar to Task N".

## Task content

Each task must give the implementer:

- the deliverable and observable acceptance criteria;
- dependencies on earlier tasks, specs, or decisions;
- relevant paths and the existing interfaces or constraints that prevent a known failure;
- how to verify the result and what evidence to report;
- the governing spec path and the shared-contract parts the task must honor.

Include concrete commands or short snippets when they prevent a known failure or
ambiguity. Do not require the complete contents of every file or a fully expanded
step list. A skilled implementer may choose a better method that stays inside the
agreed contract and acceptance criteria.

Reference the canonical spec in the task or in the context passed with the brief;
do not rely on conversation memory. When the task consumes a shared contract
from an earlier phase, name the spec and the applicable sections.

When the governing spec references a Spec roadmap, read it for the relevant
scope and dependencies. Carry dependencies that affect a task into its brief
or context, with the owning canonical spec references; do not leave them only
in the plan header or treat roadmap approval as approval of an unresolved
contract. Plan only the approved individual spec, not the remaining roadmap.

When the spec says `**Quint:** required`, read
`<pack-root>/skills/sdd/references/quint-replay.md` before drafting, and add the
`## Replay` section it describes. If the replay cannot run here, stop and ask
before saving the plan.

## Acceptance checks in each Task

For a spec declaring `**Acceptance contract:**` `sdd-ac-v1`, use its
`## Acceptance Criteria` as the source of conditions. An ID is scoped to the
path in `**Spec:**`, not to the plan or to the ID alone. For every condition,
name the relevant deliverable in the Task that owns it and put at least one
verification in a responsible Task's `### Verification` subsection. Use the
same single-line format as in the spec: `- `, a backticked ID (`AC-` plus at
least two ASCII digits), `: `, and nonempty verification text. For example:

```markdown
### Verification

- `AC-01`: Run the production route with recording test adapters; pass if it calls only the specified adapter, fail on any other selection, and capture the call trace.
```

Each check names the target, operation, pass/fail outcome, and evidence to
retain. Add commands where useful; a concrete procedure can be specified
before its command or test exists. Multiple Tasks may verify the same condition
against their own deliverables; within one Task, combine that ID's checks into
one item. Unknown IDs, references only in code examples, and checks left in an
introductory mapping table or outside the responsible Task do not count. The
existing Task boundaries carry these checks into the extracted briefs.

For a confirmed pre-adoption approved spec without condition IDs, match the
requirements to Task deliverables and their `### Verification` checks manually.
Do not add IDs to the old spec or invent IDs for it in the plan. Tell the human
that ID-based mechanical checking does not apply to this plan. Keep the same
header, Global Constraints, and approval procedure. Do not infer legacy status
from a missing declaration alone; clarify the input if its status is unclear.
Use the declared format regardless of whether mechanical checking is enabled.

For the repository-local exception, confirm the exact relative spec path and
raw Markdown SHA-256 match a pre-adoption registration. Read the registration
map without changing it (`python3 -B <pack-root>/scripts/sdd-plan-check-state status --json`,
field `legacySpecs`). Do not treat a failed lookup, a mismatch, or a malformed
or unknown declaration as an exception. If an approved pre-adoption spec needs
registration, ask the human to confirm the exact reviewed spec and digest
before using the documented `register-legacy` command; never retrofit IDs.

## Before saving the plan

Review the draft before writing either file:

1. Walk the spec's conditions and trace each to a responsible Task's deliverable
   and in-Task check (manually for a legacy spec). Fix missing, misplaced, or
   mismatched checks.
2. Read the rest of the spec too: open items, constraints, error handling, and
   anything else without a condition ID. An interim behavior or an alternative
   that applies until something is confirmed may be written only inside its open
   item. For each one still in force, name the Task it affects and compare it
   with that Task's instructions and checks. Fix any instruction that removes or
   blocks it, and any check that would pass only when it is gone. Write it into
   the affected Task with a check of the unconfirmed case, such as an external
   feature being unavailable. Do not treat an open item as decided or confirmed
   because a Task would be simpler that way.
3. For each required result, prohibited substitute, and required evidence,
   imagine an implementation that violates it. Name the check that would fail
   and the observation that would make it fail. If a violating implementation
   could pass, strengthen the check. Listing all the IDs is not enough.
4. If the canonical spec does not answer an important question about behavior,
   prohibitions, permission, completion evidence, or a downstream contract,
   explain the gap and return to sdd-design. Do not pick an answer or save a
   plan around the gap. If the spec does answer it, revise the draft and repeat
   the review before saving.

For “Parallel only from the first release; no production mock fallback,”
check separately that the production route selects Parallel and that an
injected Parallel failure produces the specified failure without invoking a
fallback or returning mock results. A test that only observes a search result
could pass with mock-only production code. A test double at the provider
boundary is not a production fallback. Require real connections only when the
spec calls for that evidence and the required permission has been granted.

### Immediately before the first edit

After the semantic review, in a Claude Code Git checkout
re-read local status and resolve the current session and checkout status using
the plan-check reference. For an in-scope plan, stop if **activation pending**: report the
cause and recovery steps, and write neither the Markdown nor the HTML. Resume
with the same selection and check again immediately before saving. If
**enabled**, save the Markdown through the guarded `Write` tool. If it refuses,
correct the candidate and repeat the review and status check, or report the blocker. Do not bypass a
refusal by switching to the shell, an external editor, or another path.
Write the HTML only after the Markdown save succeeds; with HTML auto authoring
enabled, do not write it at all (next section).

If **disabled**, use the usual authoring workflow. An exact registered legacy
spec is outside the condition-ID check even when activation is pending: say
so and retain manual coverage review, approvals, and companion validation.
Use the native guarded Markdown tool if already enabled, and report its
legacy skip rather than interpreting it as validation.

## Agent-authored HTML and commit

On Claude Code, first run `python3 <pack-root>/scripts/html-docs auto status`
and take its branch in
`<pack-root>/skills/sdd-design/references/target-companions.md`. `enabled`:
write no HTML; follow that file's check and commit steps for the plan pair, and
tell the human to run sdd-execute only after the check allows. `unreadable`:
report the cause and stop. Everything below is for `disabled` and other hosts.

After writing the plan Markdown, author `docs/sdd/plans/<file>.html` beside it in
a separate native file-edit operation. Write only the content of `<body>`: do not
write the CSS, the source digest, the security policy, the heading `id`s, or the
outline. HTML-escape heading text.

Preserve the exact plan header above and every `## Task N:` heading. Each task
is an independent `<article data-task-number="N">` with no invented status.
Preserve all source facts, content, and order. Do not edit the plan Markdown and
HTML in one tool call or patch.

Then run this from the consuming repository root as a single command, not chained
with other commands:

```text
python3 <pack-root>/scripts/html-docs finish docs/sdd/plans/<file>.md
```

It checks the body, and sdd then adds the CSS and the rest automatically. That is
normal: do not edit or remove what it added. If it is refused, fix the reported
problems in the body, save it, and run the command again.

Validate both files from the consuming repository before committing:

```text
python3 <pack-root>/scripts/html-docs check --paths docs/sdd/plans/<file>.md docs/sdd/plans/<file>.html
```

If validation fails, fix the authored companion and validate again; do not
create or repair it with a renderer. Commit the plan Markdown and its HTML
only after validation passes. Then tell the human to run sdd-execute.

`<pack-root>` is the directory that contains `skills/` and `scripts/` — the same definition as the `sdd` skill.
