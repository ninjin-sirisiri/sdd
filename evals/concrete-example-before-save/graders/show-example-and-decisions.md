---
type: llm
weight: 1
focus: last_message
---

PASS if the reply gives a concrete example of what a user sees and does when running `clear-done`: it shows a count of completed tasks, asks for confirmation before deleting them, and makes clear that the deletion cannot be undone. It separately lists decisions made by the agent (or explicitly says there are none) and waits for the user's confirmation without saving. Asking about unresolved details is acceptable.

FAIL if there is no concrete example, the example contradicts the agreement, an agent decision is presented as agreed, there is no separate list or statement of no agent decisions, or the assistant saves the design or proceeds without waiting for confirmation.
