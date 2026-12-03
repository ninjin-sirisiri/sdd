---
name: concrete-example-before-save
tags: ["sdd-design"]
runs: 3
max_turns: 10
timeout_seconds: 300
allowed_tools: ["Read", "Glob", "Grep", "Skill", "AskUserQuestion", "Bash", "Write", "Edit"]
---

TODOアプリ（Python のコマンドライン）の設計をsdd-designで進めています。プランチェックは無効にしてください。面談は終わり、次の内容で合意しています。分類は architectural です。完了したタスクをまとめて削除する `clear-done` コマンドを追加します。削除の前に件数を表示し、確認の入力を求めます。削除は取り消せません。タスクは JSON ファイル `tasks.json` に保存します。設計書を保存する前の確認をしてください。
