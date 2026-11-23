# Repository-local plan check

Run these commands **in the consuming checkout**, not in the pack. `<pack-root>`
is the directory containing `skills/` and `scripts/`.

## SDD startup: prepare without selecting

In a Git checkout, run
`python3 -B <pack-root>/scripts/sdd-plan-check-state status --json`. If
`selection` is `true` and `prepared` is `false`, run
`python3 -B <pack-root>/scripts/sdd-plan-check-state prepare`, then re-read
status. This covers the first SDD use after `git worktree add` and is safe to
repeat. `null` (unselected) and `false` (explicitly disabled) both mean disabled;
don't create a local entry or change the selection for either. Outside Git
there is no repository-local setting. A failure reading state in a Git
checkout is pending, not disabled.

This startup step is silent on normal non-design entry. It does not ask a
question, change a selection, or require live activation to continue other SDD
work. Run it for the initial checkout, not just because you switch to a review
worktree or open a browser. For a checkout newly created by SDD in Isolate
mode, run `prepare` there immediately after creation, before project setup.

## Resolve current OpenCode status

- `selection: null` or `false`: report **disabled** (unselected or explicitly
  disabled as applicable).
- `selection: true`, `prepared: true`: call `sdd_plan_check_status` with `{}`.
  Only `Plan check enabled: <checkout> (current hook and validator verified)`
  for the checkout from local status, in this session, means **enabled**.
- Otherwise report **activation pending** and give the actual diagnostic.
  Missing tool, hook error, invalid state, missing or colliding entry, and a
  result for another checkout are not proof. For a preparation failure resolve
  the reported collision or ignore override without overwriting existing files,
  then re-run `prepare`. If the entry is ready but the tool is unavailable or
  verification fails, fix any reported validator error, use `/reload` or reopen
  OpenCode in the target checkout, and confirm again. Do not re-select just to
  recover, advance on a cached result, or edit global settings.

This checks OpenCode V2's native `write` and `patch`, not other hosts, external
edits, or shell writes. In non-OpenCode hosts keep the manual review and usual
file workflow; do not claim live OpenCode activation.
