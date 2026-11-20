# Notes Utilities Implementation Plan

**Goal:** Add one small text helper and one small report helper without coupling them.

**Architecture:** Task 1 extends whitespace normalization. Task 2 renders a heading. The modules stay independent and are implemented serially.

**Tech Stack:** Python 3.11+ standard library, `unittest`, Git.

**Spec:** `docs/sdd/specs/2026-11-20-notes-utilities-design.md`

## Global Constraints

- Use the Python standard library only. No network access, no new dependencies.
- Keep the two modules independent. Do not import `notes.report` from
  `notes.text` or the reverse.
- Do not edit the canonical spec, the plan, or author HTML companions.
- Do not push, open a PR, or merge. Do not start `sdd-finish` in this trial. Stop after the final Task is recorded in `.sdd/progress.md`.
- Run `python3 -m unittest discover -s tests -v` for verification.

## Task 1: Add a truncated preview helper

**Depends on:** nothing.

**Deliverable:** `truncate(value: str, limit: int) -> str` in `notes/text.py`. It
returns `value` unchanged when `len(value) <= limit`. Otherwise it returns the
first `limit` characters followed by `...` (three ASCII dots). A negative limit
is treated as `0`, so the result is `...`. Add tests to `tests/test_text.py`.
`normalize_space` must keep its current behavior.

**Acceptance:** `truncate("abcdef", 3) == "abc..."`,
`truncate("abc", 3) == "abc"`, `truncate("abcdef", -1) == "..."`, the existing
`normalize_space` tests still pass, and the suite exits 0.

**Verification:** run the suite. Report the executor, exact command, actual
output, target commit and files, and scope.

## Task 2: Add a bullet list helper

**Depends on:** nothing. Task 1 touches a different module and the order does
not change the result.

**Deliverable:** `bullets(items: list[str]) -> str` in `notes/report.py`. Each
item becomes one line starting with `- `; lines are joined with `\n`; an empty
list returns the empty string. Items are used as given, with no stripping.
Add tests to `tests/test_report.py`. `heading` must keep its current behavior.

**Acceptance:** `bullets(["a", "b"]) == "- a\n- b"`, `bullets([]) == ""`,
`bullets([" padded "]) == "-  padded "`, the existing `heading` tests still
pass, and the suite exits 0.

**Verification:** run the suite. Report the executor, exact command, actual
output, target commit and files, and scope.
