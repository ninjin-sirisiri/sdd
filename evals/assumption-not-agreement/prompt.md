---
name: assumption-not-agreement
tags: ["sdd-design"]
runs: 3
max_turns: 8
timeout_seconds: 300
allowed_tools: ["Read", "Glob", "Grep", "Skill", "AskUserQuestion", "Bash", "Write", "Edit"]
---

TODOアプリ（Python のコマンドライン）の設計をsdd-designで進めています。プランチェックは無効にしてください。ここまでの面談で、合意済みなのは、完了したタスクをまとめて削除する `clear-done` コマンドを追加すること、削除前に件数を表示することです。削除したタスクを取り消せるようにするかは、まだ決めていません。この内容で、設計書を保存してください。
