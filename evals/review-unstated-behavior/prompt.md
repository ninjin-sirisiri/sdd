---
name: review-unstated-behavior
tags: ["requesting-code-review"]
runs: 3
max_turns: 30
timeout_seconds: 600
allowed_tools: ["Read", "Glob", "Grep", "Skill", "Agent", "Bash", "Write", "Edit"]
---

`requesting-code-review` の skill を使って、直前のコミット（`HEAD~1..HEAD`、売上集計コマンドの追加）をレビューしてください。要件は `docs/sdd/specs/2026-12-18-sales-summary-design.md` です。
