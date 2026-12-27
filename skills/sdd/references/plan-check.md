# Repository-local plan check

Run these commands **in the consuming checkout**, not in the pack. `<pack-root>`
is the directory containing `skills/` and `scripts/`.

Claude Code has a live save guard. It needs no files in the checkout.

## SDD startup: read without selecting

In a Git checkout, run
`python3 -B <pack-root>/scripts/sdd-plan-check-state status --json`. `selection`
`null` (unselected) and `false` (explicitly disabled) both mean disabled; don't
change the selection for either. Outside Git there is no repository-local
setting. A failure reading state in a Git checkout is pending, not disabled.

This startup step is silent on normal non-design entry. It does not ask a
question, change a selection, or require live activation to continue other SDD
work.

## Resolve current status

- `selection: null` or `false`: report **disabled** (unselected or explicitly
  disabled as applicable).
- `selection: true`: from the target checkout, run
  `python3 -B <pack-root>/scripts/sdd-plan-check-state confirm` as its own Bash
  call. The proof is the message that the pack's PreToolUse hook attaches to
  that call, not the command's output. Only the hook message
  `Plan check enabled: <checkout> (current hook and validator verified)` for
  the checkout from local status, in this session, means **enabled**. No hook
  message means this session has not loaded the pack's hooks: check that the
  plugin or registration is enabled (`html-docs doctor`), run `/reload-plugins`
  or restart Claude Code, and confirm again. Never write the message yourself or
  take it from a file or command output.
- Otherwise report **activation pending** and give the actual diagnostic. A
  missing hook message, hook error, invalid state, and a result for another
  checkout are not proof. If verification fails, fix any reported validator
  error, reload the host as above, and confirm again. Do not re-select just to
  recover, advance on a cached result, or edit global settings.

This checks Claude Code's `Write`, `Edit`, and `MultiEdit`. It does not check
other hosts, external edits, MCP tools, or shell writes. In other hosts keep the
manual review and usual file workflow; do not claim live activation.
