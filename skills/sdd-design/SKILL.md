---
name: sdd-design
description: Use before implementation when the work is new, the words are unsettled, an architectural change has no spec yet, or the user wants to grill a design.
---

# SDD Design

Do not invoke the Superpowers plugin, grill-with-docs, grilling, or domain-modeling. Design rules live in this skill. For bounded implementation after yes, use test-driven-development when it fits the behavior and risk.

Announce: "I'm using sdd-design."

## Entry: choose the plan check

**Only at a new design's entry.** In a follow-up turn, including a resumed or
reloaded interview, skip this whole entry section. If the human asks to
enable or disable during that design, tell them it can be changed at the
start of a new `sdd-design`; continue this design without running `select`.

Before asking the plan-check choice, read `<pack-root>/skills/sdd-design/references/plan-check-entry.md`. It holds steps 2 and 3 and the host commands.

1. If the human explicitly says enable or disable the plan check in the opening
   request, use that choice. Otherwise resolve and show the current status
   first, then ask whether to enable or disable it. Wait for the answer
   before the interview even if the repository already has a selection. This is
   a setup question, separate from the recorded design interview; do not mark it
   with a design case.

## Purpose at design entry

At a new design's entry, look for who benefits and the problem or desired
result. A feature name alone is not a purpose. If the purpose is stated,
investigate without asking; otherwise ask only for the purpose and wait before
reading code or docs. Ask one question in its own turn after any plan-check
answer. Skip on resume or explicit save confirmation.

## Classify first

To classify, read `<pack-root>/skills/sdd-design/references/exploration.md`.
Never downgrade to avoid an approval or a required spec.

If the goal needs multiple specs, decompose first and follow Spec roadmaps before
designing an individual piece. Do not refine a project that must be split as
though it were one spec.

## Explore

To investigate the repo, read `<pack-root>/skills/sdd-design/references/exploration.md`.

If this checkout records design history, also search the case before interviewing (see Confirm before saving). A recorded answer is evidence of what the person said, not a replacement for an approved document.

## Spec roadmaps

When a goal is split into multiple specs, create or update a Spec roadmap before
the detailed interview or design of the next individual spec. Before creating, reusing, or updating a roadmap, read `<pack-root>/skills/sdd-design/references/roadmap.md`.

Present the saved roadmap and wait for explicit human approval before starting
the individual spec's detailed interview or design. A chat-only outline is not
the saved roadmap. Roadmap approval accepts the split and order, not any
individual spec, implementation scope, or permission to run sdd-plan or
sdd-execute. After approval, design the selected spec through the normal
interview and approval flow; do not automatically design all remaining specs.

## Interview

Do not run `sdd-plan-check-state select` from the interview. A request to
change selection here does not begin a new design.

Prefer plain language. Explain each term at its first use anywhere in the reply,
including context before questions: code names (including proposed names), pack
terms, and English technical terms. Check before sending. For each option, say
what changes for the user if it is chosen, with a concrete example.

If an answer does not fit the question, ask again in new words or with an
example and wait. If the human says they do not understand, explain briefly
with a concrete example instead of repeating yourself. Wait: keep that question
undecided; do not guess or save in that turn.

Reassess what is unsettled after each round. Keep confirming important design
branches until they are resolved, or pause with their impact explicit if they
cannot be resolved now. A pause is not agreement or permission to save. Do not
wait for every implementation detail to be decided.

Confirm with the human:

- unagreed user-facing behavior;
- permissions, safety, and destructive operations;
- external side effects beyond an existing authorization;
- costly or irreversible changes;
- shared contracts that a later phase depends on.

Before gathering facts, deciding details, or presenting choices, read
`<pack-root>/skills/sdd-design/references/interview-practice.md`.

Facts are your job. Never ask the human for something CONTEXT.md, ADRs, README,
related specs, tests, or the codebase already answers.

Record the assumptions and reasons that affect later work; do not record every
detail.

A recommendation is not an accepted decision. Put an important open decision to
the human and wait. Do not treat a recommendation as accepted because the human
did not object to a different question. Do not manufacture agreement for an item
that blocks implementation.

Ask only what changes the design and is still unsettled: user-facing behavior,
prohibitions, permissions, acceptance criteria, and contracts a later phase
depends on. Do not re-ask settled decisions.
Put independent decisions in the same round as separate questions; ask a
dependent question only after its prerequisite is answered. Do not use a fixed
questionnaire, wait for approval after each section, or set a question quota.

Separate what must be true at completion from the prerequisites and permissions
needed to make it true. Silence, missing prerequisites, or withheld permission
do not authorize relaxing a requirement, substituting a mock or other
alternative, or deferring it. If permission needed for a current mandatory
requirement is unresolved, say what permission is needed and which requirement
it blocks, and stop the spec save. Do not write an infeasible requirement as
agreed while waiting for the human to decide permission or change the scope.

### Domain pressure

Before probing the domain, read `<pack-root>/skills/sdd-design/references/interview-practice.md`.

A glossary collision (the human's word vs CONTEXT.md) is an unsettled
prerequisite. Resolve it before questions that hang off that word.

Write resolved terms and qualifying ADRs in the same session (see below). Do not batch them until the end.

### Ungrillable and stop conditions

For questions talking cannot settle, read
`<pack-root>/skills/sdd-design/references/interview-practice.md`.
Do not keep rephrasing.

"I don't know" is an answer. Do not force a guess.

If the human says to wrap up, stop. State remaining assumptions and unresolved
items with their impact, then ask whether the understanding is shared.

## Confirm before saving

The interview settles the design. Before a spec or roadmap is written or
rewritten, reconcile the planned content with the recorded answers and the
conversation, then present it once for explicit confirmation. This is a separate
gate from the post-save document review and from implementation approval, and it
does not replace either of them.

### Recorded history

Before searching design history or asking a design question, read `<pack-root>/skills/sdd-design/references/design-history.md`.

Where this checkout records design history, search the case before writing:

```text
<pack-root>/scripts/design-history search --case <case>
```

Recorded answers are excerpts of what the person said: evidence to reconcile
agreement, not approval of a document. Never rewrite a raw record, and never
treat your reading of an answer as the person's words or consent.

Branch on the JSON `status`, never on an empty `results`:

- `unavailable` (exit 5): the store cannot be read. Stop and report the cause;
  do not guess at the answers.

### New documents

Before writing a new spec Markdown, present the goal, non-goals, and important
constraints in chat. Distinguish the results required now, prohibited
substitutes, and evidence of completion from future work. Get explicit
confirmation of this understanding. If an answer is ambiguous about what it
changes, show the difference from the previous proposal and confirm it before
saving. For a roadmap, present the split and order too. For a truly new roadmap,
confirm the split and order before saving and keep the approval after saving.
A chat outline is not a saved document.

For confirmation of a new individual architectural spec, show concrete examples
of the result for each main user-facing scenario and list the Agent decisions
with reasons so the human can object. Copy the examples to `## Examples` and
carry over every previewed agent decision with its reason into `## Agent decisions`
without additions.
Confirming the preview or authorizing the save does not make these human decisions.

List in-scope reversible decisions affecting users or later work, including
numeric defaults. An unanswered recommendation is not agreement. If you adopt
it as a reversible detail within your authority, list it; if the human must
decide, leave it open. Never put a human decision or an undecided item in
Agent decisions.

Record open items separately. Keep each important undecided item undecided,
with its impact and the point where it must be resolved. Never write an
assumption as a settled fact. If nothing is unsettled, do not invent extra
questions to fill the confirmation.

### Existing documents

For a change to an approved spec's meaning, agree on the target, the meaning
being changed, and the impact on dependent work. Use the new-document
confirmation and save a new spec at a distinct path; identify the old document
and the scope it replaces. The new spec must stand on its own for the current
requirements and acceptance criteria, including the conditions that still
apply. Leave the old spec Markdown and HTML and the old plans unchanged. A new
plan references the new spec; do not bulk-revise related old documents. A
roadmap meaning change still follows Spec roadmaps. History is evidence for
reconciliation; it does not outrank an approved document and is never a second
authority for the shared contract.

An edit that does not change meaning, such as adding a link or fixing a typo,
needs no new approval round. State what changes and why, then make it.

### When a required record is missing

If recording is enabled for the session and an answer the document depends on
cannot be obtained, stop that document's save. Say which decision is missing,
what depends on it, and how to recover: re-ask in a session where recording
works, repair the recorder, or import a named past log. Do not save the document
and do not back-fill the answer from the model later.

On a host without recording support, or in a checkout where recording is not
enabled, say plainly that automatic recording is absent. Use the current
conversation and the approved documents for the same confirmation. Every
protection above still applies except the recorder-specific stop.

## Shared specification and later phases

When a backend or other earlier-phase design will be consumed by a later phase
(a frontend, a separate spec, or another plan), identify the shared contract
during design and record it in the earlier-phase spec. Before recording the shared contract or starting a later-phase design, read `<pack-root>/skills/sdd-design/references/shared-contract.md`.

Do not implement on top of an important undecided item by inventing agreement.
Choose investigation, a small probe, or a question to the human. Independent
work may proceed. Distinguish a deliberate deferral from an unnoticed decision.

## Implementation approval

Before implementation, summarize the agreed understanding: goal, acceptance
criteria, important constraints, settled shared-contract items, and unresolved
items with their impact and when they must be resolved. Wait for explicit
approval of the spec or design scope. Only then follow Endings.

Do not wait for approval after every section or for reversible implementation
details. Re-confirm only a decision that the approval changed in a way that
affects the agreed scope, contract, risk, or cost.

Spike: grill only until the probe is specified, then the spike ending. Bounded
and architectural: reach the summary above, then confirm, then Endings.

## Target companions

Before authoring an HTML companion for a Target document, read `<pack-root>/skills/sdd-design/references/target-companions.md`.

After a successful Canonical Markdown edit:

1. Compute the current source digest and put it in the HTML head, as the reference describes.
2. Author the adjacent HTML companion in a separate native file-edit
   operation. Do not edit the Markdown and HTML in one tool call or patch, and
   never invoke the retired Markdown-to-HTML renderer.
3. Run the common validator from the consuming repository:

   ```text
   python3 <pack-root>/scripts/html-docs check --paths <target>.md <target>.html
   ```

## CONTEXT.md and ADRs

Before writing `CONTEXT.md` or an ADR, read `<pack-root>/skills/sdd-design/references/context-and-adr.md`.

Never put implementation detail in `CONTEXT.md`. Offer an ADR only when all three gates in `<pack-root>/docs/formats/adr.md` hold.

## Endings

Do not enter Endings while an important decision in the agreed scope is
unresolved without an explicit impact and resolution point, except a spike whose
probe is already specified.

**Spike:** Two or three sentences for the probe, get a nod, investigate cheaply, report a recommendation. Label leftover code throwaway. No spec or plan. Glossary/ADR writes still apply if they qualify.

**Bounded:** Short design in chat. Include concrete examples of the result and list the Agent decisions. Stop until an explicit yes. Before implementation, ask once whether to create an isolated git worktree (same prompt as sdd-execute Workspace). Already in a linked worktree, or a yes/no already recorded this conversation: do not ask. Yes: use using-git-worktrees, then implement there. No: implement in this checkout. Use test-driven-development when it fits the behavior and risk; TDD is not a gate for every bounded change. No spec file, no plan file.

**Architectural:** If a meaningful choice of approaches is still open, resolve it in the interview. Present the settled design once; do not wait for approval after each section. Run Confirm before saving, including the replacement scope and impact when changing an approved spec's meaning. Then write `docs/sdd/specs/YYYY-MM-DD-<topic>-design.md`, author the adjacent `.html` companion in a separate native file-edit operation with the current source digest, and run `python3 <pack-root>/scripts/html-docs check --paths docs/sdd/specs/YYYY-MM-DD-<topic>-design.md docs/sdd/specs/YYYY-MM-DD-<topic>-design.html`. Self-review: no placeholders, no contradictions, one interpretation per requirement, scope that fits one plan. Commit the spec plus this session's CONTEXT.md / ADR / HTML changes only after validation. Ask the human to review the spec file. Further edits during review are new commits (do not amend). After they approve, use sdd-plan. Do not use writing-plans.

Spec must record: classification, chosen approach, architecture, components, data flow, error handling, testing, goals/non-goals, consuming paths, any numeric defaults, negative requirements, or ordering guarantees that did not earn an ADR, and the shared contract when a later phase depends on it. Include `## Examples` and `## Agent decisions` under those exact English headings. Do not end the session with those only in chat.

## Acceptance contract for new individual architectural specs

Before writing a new individual architectural spec, read `<pack-root>/skills/sdd-design/references/acceptance-contract.md`.
Also read `<pack-root>/skills/sdd-design/references/spec-sections.md`.

## Pack root

`<pack-root>` is the directory that contains `skills/` and `scripts/` — the same definition as the `sdd` skill. Do not copy this SKILL.md alone into another repo.
