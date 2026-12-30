---
name: sdd-design
description: Use before implementation when the work is new, the words are unsettled, an architectural change has no spec yet, or the user wants to grill a design.
---

# SDD Design

Do not invoke the Superpowers plugin, grill-with-docs, grilling, or domain-modeling. Design rules live in this skill.

Announce: "I'm using sdd-design."

On a confused or mismatched follow-up, go straight to Re-explain and wait.

## Entry: choose the plan check

**Only at a new design's entry.** In a follow-up turn, including a resumed or
reloaded interview, skip this whole entry section. If the human asks to
enable or disable during that design, tell them it can be changed at the
start of a new `sdd-design`.

Before asking the plan-check choice, read `<pack-root>/skills/sdd-design/references/plan-check-entry.md`.

1. If the human explicitly says enable or disable the plan check in the opening
   request, use that choice. Otherwise resolve and show the current status
   first, then ask whether to enable or disable it. Wait for the answer
   before the interview even if the repository already has a selection. This is
   a setup question, separate from the recorded design interview; do not mark it
   with a design case.

## Purpose at design entry

A feature name alone is not a purpose. If the request states who benefits and
the problem or desired result, investigate without asking. Otherwise ask only
for the purpose and wait before reading code or docs. Ask one question in its
own turn after any plan-check answer. Skip on resume or explicit save
confirmation.

## Explore

### First design question

Explicit save approval: follow Confirm before saving without a new question here.
For a point the human said is still undecided, Confirm before saving asks first,
before any save procedure reference is read.
On resume, pick up where you left off.

Only for a new design with a stated purpose and a decision for the human:

1. After setup, start with documents that directly govern the named target
   (specs, ADRs, CONTEXT.md terms). Inspect its code only for a missing fact
   needed to decide.
2. Classify: spike, bounded, or architectural. When unsure, take
   the heavier path. Never downgrade to avoid an approval or a required spec.
   If the goal needs multiple specs, decompose first and follow Spec roadmaps before
   designing an individual piece. Do not refine a project that must be split as
   though it were one spec.
   If this checkout records design history, also search the case before interviewing (see Confirm before saving).
3. **Ask and stop.** Ask as soon as you find one decision for the human and have
   the facts that decision needs. Show what the user would experience with each
   option in one example. For meaningful choices, recommend one and say why, except when re-explaining.
   Use Interview's plain language. Ask one question and end the turn.

   Continue the remaining investigation after the answer. Defer broad scans,
   unrelated pointers, and authoring or validation details until then.

### Remaining investigation

To investigate the repo, read `<pack-root>/skills/sdd-design/references/exploration.md`.

## Spec roadmaps

Before creating, reusing, or updating a roadmap, read `<pack-root>/skills/sdd-design/references/roadmap.md`.

Present the saved roadmap and wait for explicit human approval before starting
the individual spec's detailed interview or design. A chat-only outline is not
saved. Roadmap approval accepts the split and order, not any
individual spec, implementation scope, or permission to run sdd-plan or
sdd-execute. After approval, design the selected spec through the normal
interview and approval flow; do not automatically design all remaining specs.

## Interview

Do not run `sdd-plan-check-state select` from the interview. A request to
change selection here does not begin a new design.

### Re-explain and wait

If an answer does not fit the question, rephrase or give an example and wait.
If they're confused, briefly show what each option does in the same concrete
scenario; don't repeat. Ask again and wait for their answer: keep that question
undecided, with no default, further design, or save.
Follow Recorded history. End this turn with the question.
Do not offer a fallback or default, even conditionally. Do not recommend one.
Do not say what you will do if they stay unsure.

### Normal interview

Prefer plain language: ask about user outcomes. Draft questions in the user's
words. Omit internal names and jargon unless needed for the human's decision.
Explain each term at its first use anywhere in the reply, including context
before questions. Use plain words for pack terms, English technical terms,
and code names (including proposed names). For each option, say what changes
for the user if it is chosen, with a concrete example. Per option, say in one sentence what
changes for the user if they choose it.

Mention an ADR number, a document name, or a code name only when the human's
decision needs it; in the question, say in plain words what it decided or does.
Likewise for operations and commands.

Before the first question about how something looks, read
`<pack-root>/skills/sdd-design/references/design-mockups.md`.

Keep confirming important design branches until they are resolved, or pause
with their impact explicit if they cannot be resolved now. A pause is not
agreement or permission to save. Do not wait for every implementation detail
to be decided.

Confirm with the human:

- unagreed user-facing behavior;
- permissions, safety, and destructive operations;
- external side effects beyond an existing authorization;
- costly or irreversible changes;
- shared contracts that a later phase depends on.

After the first answer:
Before gathering facts, deciding details, presenting choices, choosing what to
ask, or resolving a glossary collision, read
`<pack-root>/skills/sdd-design/references/interview-practice.md`.

A recommendation is not an accepted decision. Put an important open decision to
the human and wait. Do not treat a recommendation as accepted because the human
did not object to a different question. Do not manufacture agreement for an item
that blocks implementation.

Separate what must be true at completion from the prerequisites and permissions
needed to make it true. Silence, missing prerequisites, or withheld permission
do not authorize relaxing a requirement, substituting a mock or other
alternative, or deferring it. If permission needed for a current mandatory
requirement is unresolved, say what permission is needed and which requirement
it blocks, and stop the spec save. Do not write an infeasible requirement as
agreed while waiting for the human to decide permission or change the scope.

### Ungrillable and stop conditions

Do not keep rephrasing.

"I don't know" is an answer. Do not force a guess.

If the human says to wrap up, stop. Follow the wrap-up in Interview practice.

## Confirm before saving

### Ordinary preview

Before a spec or roadmap is written or
rewritten, reconcile the planned content with the recorded answers and the
conversation, then present it once for explicit confirmation. This gate is
separate from the post-save document review and implementation approval, and
replaces neither.

Do not wait for approval after each section.

### Recorded history (both paths)

Before searching design history or asking a design question, read `<pack-root>/skills/sdd-design/references/design-history.md`.

When recording, search the case before writing.

Recorded answers are excerpts of what the person said: evidence to reconcile
agreement, not approval of a document. Never rewrite a raw record, and never
treat your reading of an answer as the person's words or consent.

Branch on the JSON `status`, never on an empty `results`:

- `unavailable` (exit 5): the store cannot be read. Stop and report the cause;
  do not guess at the answers.

### New documents: ordinary preview

Before writing a new spec Markdown, present the goal, non-goals, and important
constraints in chat. Distinguish the results required now, prohibited
substitutes, and evidence of completion from future work. Get explicit
confirmation of this understanding. If an answer is ambiguous about what it
changes, show the difference from the previous proposal and confirm it before
saving. For a roadmap, present the split and order too; for a new one,
confirm them before saving and keep the approval after saving.
A chat outline is not a saved document.

When confirming a new individual architectural spec, show concrete examples
of the result for each main user scenario and list the Agent decisions with
reasons so the human can object. Copy examples to `## Examples` and
carry over every previewed agent decision with its reason into `## Agent decisions`
without additions.
Confirming the preview or authorizing the save does not make these human decisions.

### A save request with an undecided point

If the human said a point is still undecided, ask about it before reading the
save procedure references: ask once whether to decide it now or save it as
undecided, even when they confirmed the content. Wait for the answer. Say in the
options what follows if it is saved as undecided. A point you found yourself
follows the Interview rules.

If they decide it now, settle it with the Interview rules, then save. After they
answer to save it as undecided, do not ask about it again: with explicit save
approval, save it and write its impact and when it must be decided in the open
items; without it, show the content and examples and wait (one reply may carry both).

### Reconcile before saving

Before saving, list the agreements, the delegated decisions, and the open items
from the request and the conversation, and check them against the document
sections. Write agreements in the requirements and acceptance criteria, and keep
agreements out of Agent decisions. Write each delegated decision with its reason
in Agent decisions, and each open item with its impact and when it must be
decided. Fix any gap before saving.

### Document contents

An unanswered recommendation is not agreement. If you adopt
it as a reversible detail within your authority, list it; if the human must
decide, leave it open. Never put a human decision or an undecided item in
Agent decisions.

Record open items separately. Keep each important undecided item undecided,
with its impact and the point where it must be resolved. Never write an
assumption as a settled fact. If nothing is unsettled, do not invent extra
questions.

### Explicit save approval for new individual architectural specs

This applies only when no point the human said is still undecided remains, or
after they answer to save it as undecided.

If the human states that they confirmed the content and asks you to save, do not
ask for another approval even if you have not shown the Examples or Agent decisions.
Reconcile with the conversation and recorded answers; honor required-answer and
permission stops. Save Markdown at the requested path if given, author HTML
separately, and run `html-docs check`. After validation, show the Examples and
Agent decisions in the completion report as saved and ask for spec review.

Add details only within the confirmed scope. If a detail you add conflicts with the
agreed behavior, do not save; ask. Agent decisions are not human
agreement. Without explicit save approval, do not save; show the content and
examples and wait. "Proceed with the design," agreement on another question,
silence, and your own recommendation are not save approval.

### Existing documents

For a change to an approved spec's meaning, agree on the target, the meaning
being changed, and the impact on dependent work. Use the new-document
confirmation and save a new spec at a distinct path; identify the old document
and the scope it replaces. Leave the old spec Markdown and HTML and the old plans
unchanged. A new plan references the new spec; do not bulk-revise related old documents. A
roadmap meaning change still follows Spec roadmaps. History is evidence for
reconciliation; it does not outrank an approved document and is never a second
authority for the shared contract.

### When a required record is missing

If recording is enabled for the session and an answer the document depends on
cannot be obtained, stop that document's save. Say which decision is missing,
what depends on it, and how to recover: re-ask in a session where recording
works, repair the recorder, or import a named past log. Do not save the document
and do not back-fill the answer from the model later.

## Shared specification and later phases

Before recording the shared contract or starting a later-phase design, read `<pack-root>/skills/sdd-design/references/shared-contract.md`.

Do not implement on top of an important undecided item by inventing agreement.

## Implementation approval

Before implementation, read `<pack-root>/skills/sdd-design/references/implementation-approval.md`
and summarize the agreement. Wait for explicit
approval of the spec or design scope. Only then follow Endings.

## Target companions

Before saving or editing a Target document, read `<pack-root>/skills/sdd-design/references/target-companions.md`.
On Claude Code, take its `auto status` branch: `enabled` means write no HTML anywhere, only check; `unreadable` means stop.

Otherwise, after a successful Markdown edit:

1. Author the adjacent HTML companion in a separate native file-edit
   operation, never in one tool call or patch with the Markdown. Never invoke
   the retired Markdown-to-HTML renderer.
2. Run the common validator from the consuming repository:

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

For spike and bounded details, use the reference in Implementation approval.

If you used mockups, follow `Keep the chosen mockup` and `Finish` in design-mockups.md.

**Spike:** Two or three sentences for the probe, get a nod, investigate cheaply, report a recommendation. No spec or plan.

**Bounded:** Short design in chat. Include concrete examples of the result and list the Agent decisions. Stop until an explicit yes. No spec file, no plan file.

**Architectural:** If a meaningful choice of approaches is still open, resolve it in the interview. Run Confirm before saving, including the replacement scope and impact when changing an approved spec's meaning. Save at the requested path or the default in Target companions; its separate HTML edit, source digest, and validator are required. Commit the spec plus this session's CONTEXT.md / ADR / HTML changes only after validation. Ask the human to review the spec file. Further edits during review are new commits (do not amend). After they approve, use sdd-plan. Do not use writing-plans.

Include `## Examples` and `## Agent decisions` under those exact English headings; do not leave them only in chat.

## Acceptance contract for new individual architectural specs

Before writing a new individual architectural spec, read `<pack-root>/skills/sdd-design/references/acceptance-contract.md`
and `<pack-root>/skills/sdd-design/references/quint.md`.
Before drafting Examples or Agent decisions, also read `<pack-root>/skills/sdd-design/references/spec-sections.md`.
While `quint-spec check` returns `failed` or `error`, do not ask for approval of the spec.

## Pack root

`<pack-root>` is the directory that contains `skills/` and `scripts/`. Do not copy this SKILL.md alone into another repo.
