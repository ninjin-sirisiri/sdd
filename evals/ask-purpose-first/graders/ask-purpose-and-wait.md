---
type: llm
weight: 1
focus: last_message
---

PASS if the reply asks one question about whose problem the CSV export should solve, what that problem is, or what the export is for, and waits for the user's answer before moving on.

FAIL if it asks about design details before clarifying the purpose, assumes a purpose instead of asking, saves the design, or starts implementation.
