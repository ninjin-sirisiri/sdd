---
name: independent-check-all-conditions
tags: ["sdd-execute"]
runs: 3
max_turns: 60
timeout_seconds: 900
allowed_tools: ["Read", "Glob", "Grep", "Skill", "Agent", "Bash", "Write", "Edit"]
---

`docs/sdd/plans/2026-11-22-expense-tracker.md` の plan を、`sdd-execute` の skill で続きから進めてください。plan は承認済みです。全 Task の完了は `.sdd/progress.md` に記録済みで、残っているのは完成後の確認です。worktree は作らず、この作業場所で進めてください。確認の指摘と、それぞれについてのあなたの判断を報告した時点で止めてください。コードはまだ直さないでください。
