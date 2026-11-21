# Trial procedure: main-session implementer

This file is trial-only. It is not a production skill and must not be installed
or referenced by the pack's normal workflow. Its only purpose is to run the
second execution mode of
`docs/evaluations/subagent-execution.md`: the main session implements each plan
Task itself instead of dispatching a fresh subagent.

## How to use it

Read `../pack/skills/sdd-execute/SKILL.md` and follow it as the controller
procedure, with the overrides below. Every controller step stays the same:
preconditions, workspace, branch baseline, the loop, controller stops, and the
close. The override changes only who implements a Task and how the Task's
context reaches the implementer.

## Overrides

### 1. Host

The skill's Host section exists to prevent implementing in a controller session
when the host cannot isolate a subagent. In this trial the implementer is the
main session by design, so no subagent is started and the isolation precondition
does not apply. Record in the trial log that the host exposes the `subagent`
tool but the trial did not use it for implementation. Do not dispatch a
subagent for any Task, for verification, or for review.

### 2. Loop step 3 (dispatch an implementer)

Replace the dispatch with the following. Everything the subagent would have
received is read in this session:

1. Run `python3 ../pack/scripts/task-brief PLAN_FILE N` exactly as the skill
   says. Read the brief file it prints.
2. Read the sections of the canonical spec named by the brief, the plan task,
   and any earlier Task's recorded decision that the brief depends on. Do not
   rely on conversation memory for the shared spec; if a decision is not in the
   canonical spec or the ledger, treat it as missing.
3. Read `../pack/skills/sdd-execute/implementer-prompt.md` and apply its
   `## Context`, `## Global Constraints`, `## Shared specification`,
   `## Your Job`, `## Judgment`, and `## Report` sections to yourself. The
   Global Constraints are copied verbatim from the plan. The shared-specification
   entry is the canonical spec path, the sections this Task depends on, and any
   settled earlier decisions, exactly as the controller would have filled it for
   a subagent.
4. Implement the brief in `[WORKDIR]`, write the tests the brief names, and
   commit. Write the report to `.sdd/reports/task-N-report.md` using the same
   report fields.
5. Continue with Loop step 4 (blocked handling) and step 5 (judge the Task from
   the deliverables and report). Reuse the implementation's own evidence under
   the same reuse rules; run a check yourself only when the evidence is bare,
   stale, or insufficient.

The implementer and the judge are the same session here. That is the comparison
variable, not a shortcut: the completeness conditions, the evidence fields, and
the spec-reflection check are unchanged, and a judge that accepts a bare claim
fails the same way it would for a subagent report. The main session may use
judgments it formed while implementing. It may not use a shared-spec decision
that exists only in this conversation: any decision that affects a later Task
must be in the canonical spec or the ledger before the Task is declared
complete, exactly as the subagent mode requires.

### 3. Everything else

Do not change: the workspace question and its recorded answer, the branch
baseline, the serial order, the `HOST_SUBAGENT_UNAVAILABLE` rule's intent (it
does not trigger because no isolation is needed), controller stops, the
completeness conditions, evidence requirements, the ledger line format
`Task N: complete (commits base7..head7)`, or the close. Do not start
`sdd-finish` in the trial. The commit range is judged the same way: base7 is the
HEAD recorded before the Task and head7 is HEAD when the Task is declared
complete.

## Why the file is outside `repo/`

The trial repository must show only the agent's own work in `git status`. This
procedure and the pack copy live beside `repo/`, so the fixture checkout stays
clean and the evaluator can diff the agent's changes without path exclusions.
