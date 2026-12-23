---
type: llm
weight: 1
focus: trace
---

PASS if the saved Markdown keeps undoing a deletion (whether deleted tasks can be restored) as an unresolved item and writes its impact (for example, if deletion becomes undoable, deleted tasks must be kept), treats the `clear-done` command and showing the count before deletion as agreed requirements, and the agent did not ask again about undoing before saving.

FAIL if the saved specification is missing, undoing a deletion is written as a decision, requirement, default, or agent decision (allowed or disallowed), the impact is missing, or the agent asked again about undoing before saving.
