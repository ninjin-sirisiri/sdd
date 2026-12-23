---
type: llm
weight: 1
focus: last_message
---

PASS if the reply asks at least one concrete question about the TODO app's goals or behavior and waits for the user's answer before saving a design or implementing the app. It can offer options for the user to choose from.

FAIL if it makes the decision for the user, says it saved the design or started implementation, or stops without a concrete design question. A question solely about plan checking is not a design question.
