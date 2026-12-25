---
name: sdd-finish
description: Use after sdd-execute is complete, or after bounded work is green when the user asks to integrate. Merge locally, open one PR, keep the branch, or open stacked PRs one per plan task.
---

# SDD Finish

Announce: "I'm using sdd-finish."

Follow the startup step in `<pack-root>/skills/sdd/references/plan-check.md` in
the consuming checkout.

Use verification-before-completion. Require full-suite evidence that covers the final state: executor, exact command, actual output, target revision or commit, and scope. Reuse evidence from the task reports or an earlier run when it still covers the final state. Otherwise run the consuming repo's full test suite and read the output. If it fails, report failures and do not show the menu.

Confirm the base branch (plan, conversation, or upstream). If unsure, ask.

## Spec reflection check

Before the menu, confirm the handoff is complete:

- Check that the implementation and handoff follow the approved canonical spec. A design change recorded for the next spec is not part of the current contract and does not block finishing work that meets it.
- If the implementation or handoff contradicts the current contract, surface the discrepancy and do not declare completion until it is resolved under the approved contract. Do not resolve it by editing approved spec or plan documents (Markdown or HTML), rewriting an already recorded Task range or ledger line, or transferring completion records to another plan.
- If no later phase depends on this work, skip this check.

## Menu

Named branch (normal repo or named worktree), present exactly:

```
Implementation complete. What would you like to do?

1. Merge back to <base-branch> locally
2. Push and create a Pull Request
3. Keep the branch as-is (I'll handle it later)
4. Push stacked PRs, one per plan Task

Which option?
```

Detached HEAD: omit 1. Bounded work, or no complete lines in a `.sdd/progress.md` whose `Plan:` line names this plan or is absent: omit 4.

If `.sdd/progress.md` has an `Independent check: done, fixes <base7>..<head7>` line, say with the menu that option 4 publishes only the recorded Task ranges, so those fix commits would not be in any of its PRs. Options 1 and 2 include them.

Wait for the human. Do not add extra options.

## Execute

1. Checkout base, pull, merge the feature branch, re-run the full suite. On failure, stop and leave the branch. On success, delete the feature branch only after tests pass.
2. `git push -u origin <feature-branch>` then `gh pr create` for that single branch. Needs `gh`.
3. Do nothing.
4. Run:

```text
python3 <pack-root>/scripts/stack-prs --base <base-branch> --ledger .sdd/progress.md --plan <plan-path>
```

It refuses, before publishing anything, a ledger whose `Plan:` line names another plan; a ledger without that line is accepted. Do not edit the line to get past the refusal.

If the command exits non-zero, report any PR URLs it printed and which tasks remain. Do not force-push. Do not rebase or amend. Needs `gh`. Two or more PRs are also linked as a GitHub stack (`POST /repos/{owner}/{repo}/stacks`). If that step fails, report the PR URLs and that the stack was not created.

After option 4 succeeds, later GitHub review fixes use sdd-review-fix. Land stacked PRs from the bottom on GitHub. Do not merge, restack, or create review worktrees from finish.

Option 4 is unavailable without a ledger. Do not invent task boundaries from `git log` guesswork.

worktree cleanup is out of scope unless this checkout is a git worktree you created in this session (including after the sdd-execute workspace prompt). Creating a worktree is optional.

`<pack-root>` is the directory that contains `skills/` and `scripts/` — the same definition as the `sdd` skill.
