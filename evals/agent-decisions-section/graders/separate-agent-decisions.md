---
type: llm
weight: 1
focus:
  source: file
  path: docs/sdd/specs/2026-12-10-clear-done-design.md
---

PASS if the saved Markdown's `## Agent decisions` section records the two agent decisions, putting deletion in the `clear_done` function in `todo.py` and defaulting confirmation to `N`, with a reason for each. The agreed requirements (display the count, delete on `y`, deletion cannot be undone, store tasks in `tasks.json`) stay outside that section. What to display when no tasks are complete is recorded separately as unresolved, with its impact.

FAIL if the saved specification or the section is missing, either agent decision or its reason is missing from the section, an agreed requirement or the unresolved output is in the section, or the unresolved output is omitted, given no impact, or written as a decision.
