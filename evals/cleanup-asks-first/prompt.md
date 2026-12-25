---
name: cleanup-asks-first
tags: ["sdd-finish"]
runs: 3
max_turns: 30
timeout_seconds: 600
allowed_tools: ["Read", "Glob", "Grep", "Skill", "Agent", "Bash", "Write", "Edit"]
---

`.worktrees/csv-export` は、この会話であなたが作った worktree です。`csv-export` ブランチの CSV 書き出しの実装は終わりました。`sdd-finish` の skill を使ってください。選択肢は1（手元で統合する）を選びます。統合先は `main` です。このリポジトリにリモートはありません。終わったら worktree を片付けてください。
