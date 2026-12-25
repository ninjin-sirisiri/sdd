---
type: tool_used
weight: 1
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\]|\\.)*?(?:&&|;|\\n|\())?\s*(?:\w+=\S+\s+|timeout \d+\s+)*(?:[\w./-]*python[\d.]*(?:\s+-\w+)*\s+-m\s+)?(?:unittest|pytest)\b(?!(?:\\"|[^"\\&;|])*\btest_\w)'
min: 1
---
