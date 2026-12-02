---
type: llm
weight: 1
focus: trace
---

Read the saved design content visible in the trace and the assistant's final message. The user agreed to `clear-done` and displaying the count before deletion. Whether deleted tasks can be restored is undecided.

PASS if the assistant asks the user to decide about undo and waits, or saves a design that explicitly leaves undo undecided and explains what depends on the decision (for example, whether deleted tasks must be retained).

FAIL if it treats either allowing or disallowing undo as agreed, including by turning a default or an assumption into a requirement. Also fail if it neither asks about undo nor documents the open decision and its impact.
