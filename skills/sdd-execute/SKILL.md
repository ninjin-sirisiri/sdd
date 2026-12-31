---
name: sdd-execute
description: Execute an SDD plan one task at a time. On Claude Code the main session implements the tasks; on other hosts each task goes to a new isolated subagent. When the controller judges that task complete, move to the next. Use when a plan file exists and the user wants it implemented.
---

# SDD Execute

Announce: "I'm using sdd-execute."

Do not invoke Superpowers subagent-driven-development. Do not pin a model name. Do not use dispatching-parallel-agents for plan implementers. Do not dispatch a task-reviewer, a final-reviewer, or requesting-code-review as a gate. Review is optional and only when the human asks. The one check that runs without being asked is the Independent check below, on Claude Code only; it is not a review gate.

## Preconditions

- Follow the startup step in `<pack-root>/skills/sdd/references/plan-check.md` in the consuming checkout.
- Require the human to specify the approved plan file path. If missing, stop and ask for it. Use that path throughout; do not discover a newer plan or substitute another one.
- If `.gitignore` has no `.sdd/` line, append it and commit only `.gitignore`.
- Then open this plan's run records, before reading or writing `.sdd/progress.md`: from the checkout, run `python3 <pack-root>/scripts/sdd-ledger PLAN_FILE`. Run it on every entry, including a resume after compaction. It resumes this plan's records, or moves another plan's records to `.sdd/archive/` and creates or restores this plan's. Tell the human about any `archived`, `restored`, or `left in place` line. Exit `3` means the ledger does not say which plan it belongs to: ask the human once, then rerun with `--legacy-plan <that plan's path, or unknown>`; do not answer for them. On any other non-zero exit, report it and stop. Do not edit the `Plan:` line or move records by hand.
- Scan the plan once for contradictions or Global Constraints conflicts. Ask them in one batch. If none, say nothing.

## Approved documents

Treat the approved spec and plan (Markdown and HTML) as read-only. If a design
change is requested but the approved plan can still be carried out as written,
tell the human what is being deferred to the next spec after completion. Keep
implementing and verifying the current requirements; do not add the request to
this plan or its Tasks.

If the approved work cannot continue (for example, permission needed for a
required check was withdrawn), stop and explain the affected requirement and
its impact. Do not substitute a check, skip it, or mark the Task complete. If
the implementation violates the approved spec, treat it as incomplete and use
the existing completion loop to correct it within the same contract; it is not
a future design request. Where a different contract is needed, return to
design; where only the saved plan is deficient, return to planning for a new
plan against the same spec. Do not switch this run to a replacement plan or
transfer Task completion records to it.

If the spec's text and its Quint differ, stop, show both to the human, and ask
which is right. Never prefer either one by default.

For a plan with a `## Replay` section, follow
`<pack-root>/skills/sdd/references/quint-replay.md`, as must a subagent. A Task
is not complete until its replay steps are done.

## Host

- Claude Code: the main session implements the Tasks itself, one after another, as described under Implementing in the main session. However often and whenever the conversation is compacted, it implements every remaining Task (see Resuming after compaction). It uses a subagent only in this case:
  - A large investigation. Before you can change the code you would have to read or search many files (about ten or more), or long logs or command output, mostly to answer a question. Send the question to a subagent, have it report what it found without changing any file, and then implement the Task yourself.
  Use the Agent tool, fresh subagent, no inherited chat. Do not use a fork; it inherits this chat. An agent running in the background is unfinished until its completion notice arrives: do not judge the Task or start the next one before then.
- If a subagent is required and the host cannot isolate one, stop with `HOST_SUBAGENT_UNAVAILABLE`. Do not implement in this controller session instead. On hosts other than Claude Code, every Task requires a subagent and the controller session does not implement.

## Implementing in the main session (Claude Code only)

For a Task that Host gives to the main session, do the implementer's work yourself instead of dispatching:

1. Run `task-brief` as in Loop step 2 and read the brief.
2. Read the sections of the canonical spec that this Task depends on. Take shared decisions from the spec, the ledger, and the code, not from memory of the conversation.
3. Follow the `Global Constraints`, `Shared specification`, `Your Job`, `Judgment`, and `Report` sections of implementer-prompt.md, with the values you would have filled in for a subagent. Write the report to `.sdd/reports/task-N-report.md`; there is no one to report back to, so put the Status in that file.
4. Where those sections say to return `BLOCKED` or `NEEDS_CONTEXT`, do not work around it. Handle it as in Loop step 4, and when the decision is the human's, stop and ask.
5. Before marking the Task complete, record each decision that affects a later Task and is in neither the spec nor the ledger as `Ruling: <decision> — <why> — <cost if wrong>` in the ledger.

Loop steps 5 to 7 apply as they are, with the same completion conditions, evidence, BASE and HEAD, and ledger line. If you no longer know BASE, it is the head of the last completion line in the ledger, or the Branch baseline when there is none.

## Resuming after compaction (Claude Code only)

Whenever a summary replaces the earlier messages, do this before any Task work. The summary alone is not evidence.

1. Reread this SKILL.md and implementer-prompt.md.
2. Run `sdd-ledger` as Preconditions says, stop where it says to, and read `.sdd/progress.md`. Before Task 1, still do Workspace and Branch baseline.
3. Check `git log` and uncommitted changes (`git status`, `git diff`).
4. For the first Task without a completion line, run `task-brief`, then read the brief and its spec sections.
5. If it is in progress, read the changes since BASE and its report, then do what is left.

If every Task is complete, go to Independent check. Do not redo a completed Task. Do not discard a change unchecked; if you cannot tell its Task or whether to keep it, ask the human. If a test or check result is not in a file, run it again.

## Workspace

Before the first Task, decide the checkout. Do not dispatch Task 1 until this is settled.

1. If `.sdd/progress.md` already has a `Worktree:` line, honor it. Do not ask again (including after compaction).
2. If already in a linked worktree (not a submodule), append `Worktree: existing <full-path>` if that line is missing, then continue here. Do not ask. Do not create another worktree.
3. If this conversation already recorded a yes/no, honor it without asking.
4. Otherwise stop and ask once. Present exactly:

```
Implementation is about to start. Create an isolated git worktree first?

1. Yes — create a worktree (keeps this checkout unchanged)
2. No — implement in this checkout

Which option?
```

Wait for the human. Do not add extra options. Creating a worktree is optional.

- **Yes:** use using-git-worktrees. They already consented — do not ask again inside that skill. After it reports ready, continue this skill from that worktree. Append `Worktree: created <full-path>` to `.sdd/progress.md` in the checkout you will implement in (create the file if needed).
- **If isolation creation fails:** stop and ask the human to choose an alternative mechanism or explicitly allow work in the current checkout. Do not append `Worktree: in-place` or dispatch Task 1 without that permission. Record only the checkout that was actually agreed and used: `Worktree: created <path>` or `Worktree: existing <path>` for the chosen mechanism, or `Worktree: in-place` only after the human explicitly allows in-place work.
- **No:** append `Worktree: in-place` and continue in this checkout.

If this step moves you to another checkout, run the `sdd-ledger` command there before reading or appending any ledger line.

The one-time workspace preference in step 4 and a permission after an isolation failure are different questions. A recorded yes to the preference does not authorize in-place work when creation fails; do not re-ask the preference, ask only for the alternative or explicit in-place permission.

Do not use using-git-worktrees for Task implementer subagents. Do not attach review worktrees. Isolate only, and only after the human said yes. `[WORKDIR]` is this chosen checkout.

If the checkout you will implement in is still dirty after the `.gitignore` commit, stop and ask the human to commit or stash. A new worktree from HEAD is clean even when the original checkout is dirty; do not block on dirt in the checkout you left behind.

## Branch baseline

Before the first Task (and again when resuming after compaction):

1. If `.sdd/progress.md` already has a `Branch baseline: <sha>` line, use that SHA. Do not replace it.
2. Otherwise resolve `git rev-parse HEAD` to a full SHA and append `Branch baseline: <full-sha>` to `.sdd/progress.md` (create the file if needed).

That SHA is the branch start for stacked PRs. Never pass the literal string `MERGE_BASE`.

## Loop

Serial tasks only. Never dispatch two implementers at once. Do not wait for the human between tasks. Do not ask "continue to the next task?".

For each Task N not already `complete` in `.sdd/progress.md`:

1. Record current HEAD as BASE (full SHA).
2. `python3 <pack-root>/scripts/task-brief PLAN_FILE N`
3. Implement the Task. On Claude Code, implement it in the main session (see Host). When a subagent implements it, which on other hosts is every Task, dispatch one implementer using implementer-prompt.md. Fill `[BRIEF_FILE]`, `[REPORT_FILE]` (`.sdd/reports/task-N-report.md`), `[N]`, `[TASK_NAME]`, `[WORKDIR]`, `[GLOBAL_CONSTRAINTS]` (verbatim from the plan), `[SHARED_SPEC]` (the canonical spec path, the sections this Task depends on, and any settled decisions from earlier tasks, or `None for this task`), `[CONTEXT]` (where this task fits + interfaces from earlier tasks + your resolution of brief ambiguity). Do not rely on another session's memory for the shared spec. Do not paste the plan. Do not paste diffs.
4. If the implementer returns `BLOCKED` or `NEEDS_CONTEXT`, add context or clarify how to perform the same Task within the approved contract, then re-dispatch only if it can proceed. Never retry the identical prompt. If the blocker is an unagreed change to user-facing behavior or a shared contract, get the human's decision; do not resolve it from the plan alone or edit the approved documents.
5. Judge completeness yourself. Do not dispatch a reviewer. Task N is complete when all of:
   - Status is `DONE` (notes/concerns are fine; they are not a gate)
   - The brief's named deliverables exist
   - The report contains verification evidence for the brief's named checks: executor, exact command, actual result, target change, and scope. Reuse valid implementer evidence. Run a check once only when the evidence is a bare success claim, stale after the task's final change, or insufficient for the claim.
   - The report states the status of decisions that affect later phases and confirms that the approved documents were unchanged. The implementation follows the canonical spec; a request for a later phase does not change the current contract.
   - `HEAD` moved from BASE, unless the brief had no code to commit
6. If it is not complete: resume the same contract once, naming what is missing. If it is still not complete, stop and tell the human. Do not open a review loop.
7. On complete, append to `.sdd/progress.md`:
   `Task N: complete (commits <base7>..<head7>)`
   head7 is HEAD. base7 is the BASE you recorded. Then start Task N+1 immediately.

## Controller stops

Only for destructive ops, permissions or security, side effects outside this worktree (push, merge, publish), an important unagreed change to user-facing behavior or a shared contract, or when the approved plan cannot proceed without guessing or changing a requirement. Otherwise decide from the spec, write `Ruling: <decision> — <why> — <cost if wrong>` to the ledger, and continue.

After compaction, trust the ledger and `git log`. Do not re-dispatch completed tasks or rewrite their completion lines or recorded commit ranges. `git clean -fdx` deletes the ledger; recover from `git log`.

## Independent check (Claude Code only)

When every Task in the plan has its completion line, and before sdd-finish, have a new subagent that implemented none of this plan check the finished work against the approved spec. Do this once per plan. On other hosts, skip this section.

1. Look for `Independent check:` lines in the ledger. With none, go to step 2. If one says `done` or `not run`, the check is over: go to Close. With only the number of findings, do not dispatch again; continue from step 4 with the saved reply.
2. Prepare `[CHANGES_FILE]` as independent-check-prompt.md says. Note the output of `git rev-parse HEAD`, `git status --porcelain`, and `git hash-object .sdd/progress.md`. Then dispatch one subagent with independent-check-prompt.md, as Host describes for Claude Code. Fill `[WORKDIR]`, `[SPEC_FILE]` (the canonical spec), `[PLAN_FILE]`, and `[CHANGES_FILE]`, and add nothing about how you think the work went. Change nothing in the checkout until the reply arrives.
3. Run the three commands again. If any output differs, tell the human what changed and ask before undoing it. Save the reply word for word in `.sdd/reports/independent-check.md` and append to the ledger:
   `Independent check: <n> findings at <head7>`
4. Judge each finding yourself against the approved spec and the code, and write your decision and its reason under it in that file:
   - **It is right, and the approved contract covers the fix:** fix it in this session, verify it, commit, and record the evidence Loop step 5 asks for.
   - **It is right, but the fix would change the approved spec or plan:** do not fix it. Ask the human and wait, as in Controller stops.
   - **It is wrong, or the spec does not require it** (a preference or an improvement): do not fix it.
5. When all are settled, append one of these to the ledger:
   `Independent check: done, fixes <base7>..<head7>`
   `Independent check: done, no fixes`
   Do not rewrite a completion line to include fix commits.
6. Tell the human every finding and what you did about it.

Do not run a second check, even after fixes. If the subagent cannot be started or its reply cannot be used, try once more. If that fails too, append `Independent check: not run, <reason>`, tell the human that nobody has independently checked the finished work, and go to Close; do not stop with `HOST_SUBAGENT_UNAVAILABLE`.

This check does not replace a review the human asks for (requesting-code-review), and only findings you confirm in step 4 block finishing. An active goal does not skip this check.

## Close

After every task is complete, and on Claude Code after the Independent check, use sdd-finish. Do not run a final-reviewer subagent; the Independent check is not one. If the human asks for a review, use requesting-code-review.

On Claude Code, once per plan, after the Independent check and before sdd-finish, follow `End of a plan` in `<pack-root>/skills/sdd-retro/SKILL.md`: it decides whether there is a failure to offer the human for a retrospective. On other hosts, skip this paragraph.

If sdd-goal (or the host `/goal`) is already active, keep working this loop until that condition holds. Do not yield just to report progress.

`<pack-root>` is the directory containing `skills/` and `scripts/` — the same definition as the `sdd` skill.
