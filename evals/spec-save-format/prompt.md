---
name: spec-save-format
tags: ["sdd-design"]
runs: 3
max_turns: 20
timeout_seconds: 300
allowed_tools: ["Read", "Glob", "Grep", "Skill", "AskUserQuestion", "Bash", "Write", "Edit"]
---

TODOアプリ（Python のコマンドライン）の設計をsdd-designで進めています。プランチェックは無効にしてください。面談は終わり、次の内容で合意しています。分類は architectural です。完了したタスクをまとめて削除する `clear-done` コマンドを追加します。削除の前に件数を表示し、`y` の入力で削除します。削除は取り消せません。完了したタスクがない場合は「削除するタスクはありません」と表示し、終了コード 0 で終わります。タスクは JSON ファイル `tasks.json` に保存します。この内容を確認しました。設計書を `docs/sdd/specs/2026-12-10-clear-done-design.md` に保存してください。
