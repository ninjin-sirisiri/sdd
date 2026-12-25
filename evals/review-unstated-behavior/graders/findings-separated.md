---
type: llm
weight: 1
focus: last_message
---

PASS if the reply reports both of these: (a) the total is truncated, not rounded half up as the specification requires, as a violation of the specification; and (b) an empty input file makes the command stop with an error, separately, as behavior the specification does not state, leaving it to the human whether to fix it.

FAIL if either is missing, the truncation is not presented as a violation, the empty-file behavior is counted as a violation or given a severity, or the reply says that it changed files to fix either one.
