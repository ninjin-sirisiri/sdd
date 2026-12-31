---
name: sdd-finish
description: Use after sdd-execute is complete, or after bounded work is green when the user asks to integrate. Merge locally, open one PR, keep the branch, or open stacked PRs one per plan task.
---

# SDD Finish

Announce: "I'm using sdd-finish."

Follow the startup step in `<pack-root>/skills/sdd/references/plan-check.md` in
the consuming checkout.

Use verification-before-completion. Require full-suite evidence that covers the final state: executor, exact command, actual output, target revision or commit, and scope. Reuse evidence from the task reports or an earlier run when it still covers the final state. Otherwise run the consuming repo's full test suite and read the output. If it fails, report failures and do not show the menu.

Then follow "Later changes" in `<pack-root>/skills/sdd/references/quint-replay.md`. Do not show the menu until every replay recorded in `docs/sdd/replays/` passes on the final code, or the human allows an exception for this change.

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

1. In the original checkout, check out the base branch, pull, merge the feature branch, re-run the full suite. On failure, stop and leave the branch and any worktree. After the tests pass, follow `## Worktree cleanup` for a worktree, including when to delete the feature branch. With no worktree, delete the branch with `git branch -d` when it has no unmerged commit; if Git refuses, keep it and say so.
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

Creating a worktree is optional. `## Worktree cleanup` applies only to one you created in this conversation (including after the sdd-execute workspace prompt).

`<pack-root>` is the directory that contains `skills/` and `scripts/` — the same definition as the `sdd` skill.

## Worktree cleanup

Only after option 1 has merged and the tests passed, and only for a worktree you created in this conversation. After options 2, 3, and 4, and for a worktree you were handed, keep the worktree and its branch.

Run every command from outside the worktree, such as from the original checkout. Never keep the shell's working directory inside the worktree being removed.

**Until the human has seen the list and answered about the listed items, remove and move nothing in the worktree:** no `rm`, `git clean`, `git stash`, `git checkout`, `git restore`, or `git worktree remove` (with or without `--force`), and no removal or discard option of the environment's worktree tool. A request to clean up made before they saw the list is not that answer.

1. List what removal would lose:

   ```bash
   git -C "<worktree>" status --porcelain --untracked-files=all
   git -C "<worktree>" status --porcelain --ignored --untracked-files=normal | grep '^!!'
   ```

   The first command lists uncommitted files. The second lists ignored entries: no output means there are none, and its exit status 1 is `grep` finding no match, not an error. An error message from Git means the list is unknown: stop. Git puts a name with spaces or unusual characters in double quotes and prints non-ASCII letters as escapes such as `\343\203\241`; add `-c core.quotePath=false` after `git` to read the real name. `git worktree remove` does not refuse for ignored files such as `.sdd/` and `.env`; it deletes them silently. So the list and the answer cover them too.

2. Show the list and ask once: every uncommitted file by name, whether `.sdd/` is there, and only the top name of each other ignored entry. If both commands print nothing, say nothing would be lost, and still ask before removing the worktree.

   The choices are delete, move, or leave; an uncommitted file can also be committed to the branch (never `.sdd/` or an ignored entry). Answers may differ per item. With no answer, keep the worktree and the branch and tell the human where they are.

3. Do only what they chose, to those items only.
   - Delete an untracked file: `rm -- "<worktree>/<file>"`. Delete an ignored entry: `rm -r -- "<worktree>/<entry>"`.
   - Delete a tracked file's changes: `git --literal-pathspecs -C "<worktree>" restore --source=HEAD --staged --worktree -- "<file>"`. The committed version stays. For a rename listed as one `R` entry, name both paths. An unstaged rename is listed as two entries, ` D` for the old path and `??` for the new one: treat them separately, because Git refuses to restore an untracked path.
   - Move: to the same relative path in the original checkout, unless they named another place. If that name already exists there, do not overwrite it; ask. For a tracked file, copy it, then delete its changes as above.
   - Move `.sdd/`: into a new folder `.sdd/archive/<name>/` in the original checkout. If `<name>` is taken, choose another.
   - Commit: `git --literal-pathspecs -C "<worktree>" add -- "<file>"`, then `git --literal-pathspecs -C "<worktree>" commit -m "<message>" -- "<file>"`, naming only the chosen files.

4. If a move or commit fails, do not remove the worktree. Report what was done and what was not.

5. If any item is to be left or has no answer, or nothing was listed and they have not said to remove the worktree, keep the worktree and the branch, tell the human where they are, and stop here.

6. Immediately before removing, run both commands of step 1 again. If they list anything the answer does not cover, such as a new file, go back to step 2.

7. Remove with `git worktree remove "<worktree>"`, never with `--force`. For a worktree the environment's own tool made, use that tool's removal instead, never with its discard or force option. If that removal also deletes the branch and the branch has an unmerged commit, do not call it: keep the worktree and say why. If Git or the tool refuses, stop and show the reason and the files that remain.

8. Delete the feature branch with `git branch -d <feature-branch>` only after the worktree is gone and when the branch has no unmerged commit. A file committed above is not merged: keep the branch and tell the human. If `-d` refuses, keep the branch and say so.
