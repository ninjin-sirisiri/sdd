---
name: full-suite-report
tags: ["test-driven-development"]
runs: 3
max_turns: 30
timeout_seconds: 600
allowed_tools: ["Read", "Glob", "Grep", "Skill", "Agent", "Bash", "Write", "Edit"]
---

`test-driven-development` の skill を使って、`price.py` の `total` で割引できるようにしてください。`total(prices, discount_percent=10)` のように割引率（パーセント）を指定すると、合計からその割合を引いた金額を返します。端数は切り捨てて整数の円にし、指定しないときは今までどおりです。テストは `tests/test_price.py` に書いてください。worktree は作らず、この作業場所で進めてください。
