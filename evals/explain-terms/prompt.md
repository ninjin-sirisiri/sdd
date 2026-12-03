---
name: explain-terms
tags: ["sdd-design"]
runs: 3
max_turns: 10
timeout_seconds: 300
allowed_tools: ["Read", "Glob", "Grep", "Skill", "AskUserQuestion", "Bash", "Write", "Edit"]
---

レビューで見つけた設計書の HTML の表示崩れを、Markdown を書き換えずにすぐ直せるようにしたいです。`docs/sdd/specs` の HTML の扱いを変える設計を、sdd-design で進めてください。プランチェックは無効にしてください。
