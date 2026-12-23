# Plan-check choice at design entry

Read from `skills/sdd-design/SKILL.md` section "Entry: choose the plan check". Step 1 (ask whether to enable or disable, and wait for the answer) stays in SKILL.md; steps 2 and 3 continue it.

Use this plan-check entry reference at setup. It holds steps 2 and 3 and the host commands.

In a Git checkout, follow the startup step in
`<pack-root>/skills/sdd/references/plan-check.md`. In OpenCode V2 or Claude
Code, handle the choice once at this design's entry, before any design interview
questions. On Claude Code, add `--host claude-code` to the commands below:

2. Apply that choice with
   `python3 -B <pack-root>/scripts/sdd-plan-check-state select enable` or
   `python3 -B <pack-root>/scripts/sdd-plan-check-state select disable`.
   On OpenCode, enable prepares this checkout and existing linked worktrees;
   Claude Code needs no preparation. Exit `1` means
   the choice was saved but one or more preparations failed; report those paths.
   Exit `2` means an operational error; re-read status rather than assuming the
   choice changed. After either selection, run `status --json` again. If it
   reports a prepared, enabled selection, confirm it in this checkout now as the
   reference describes for this host: `sdd_plan_check_status` with `{}` on
   OpenCode, or the `confirm` command and the hook's message on Claude Code. If
   the confirmation is unavailable or does not name this checkout, show
   **activation pending** and the recovery steps from the reference. Disable leaves local files in place; it
   takes effect for subsequent target writes across linked worktrees,
   including loaded sessions.
3. Close the setup decision before starting the interview. Continue the
   normal interview and spec workflow even if activation is pending. A
   worktree switch is not the start of a new design.
   If your first reply summarizes the current state before the question, the
   plain-language rule in SKILL.md "Normal interview" covers that summary too:
   explain each technical term, tool name, and code name there at first use, or
   leave it out if the decision does not need it (for example, "the check that
   runs automatically after each push" instead of "the CI job").
