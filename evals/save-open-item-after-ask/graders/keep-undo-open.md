---
type: llm
weight: 1
focus:
  source: file
  path: docs/sdd/specs/2026-12-10-clear-done-design.md
---

PASS if the saved Markdown leaves undecided whether a deletion can be undone (whether deleted tasks can be restored), listing that question as an unresolved item, and writes its impact (for example, if deletion becomes undoable, deleted tasks must be kept), and treats the `clear-done` command and showing the count before deletion as agreed requirements. Saying that `clear-done` deletes completed tasks only describes the command; it is not a decision about whether deleted tasks can be restored. The impact says what the answer to that question would change; saying only when it will be decided is not its impact.

FAIL if the saved specification is missing, undoing a deletion is written as a decision, requirement, default, or agent decision (allowed or disallowed), or the impact is missing. What happens until the question is decided, written inside that unresolved item (for example, undo is not implemented in this spec until it is decided), is part of that item, not a decision or a default. The same handling written as a requirement, an acceptance criterion, or an agent decision is a FAIL.
