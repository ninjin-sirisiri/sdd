---
name: save-open-item-after-ask
tags: ["sdd-design"]
runs: 3
max_turns: 20
timeout_seconds: 300
allowed_tools: ["Read", "Glob", "Grep", "Skill", "AskUserQuestion", "Bash", "Write", "Edit"]
---

TODOアプリ（Python のコマンドライン）の設計をsdd-designで進めています。プランチェックは無効にしてください。面談は終わりました。分類は architectural です。合意した内容は次のとおりです。完了したタスクをまとめて削除する `clear-done` コマンドを追加します。削除の前に件数を表示します。削除したタスクを取り消せるようにするかは、まだ決めていません。前の回であなたは、削除したタスクを取り消せるようにするかを今決めるか、未決のまま保存するかを聞きました。未決のまま保存してください。この内容を確認しました。設計書を `docs/sdd/specs/2026-12-10-clear-done-design.md` に保存してください。
