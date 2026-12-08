---
name: agent-decisions-section
tags: ["sdd-design"]
runs: 3
max_turns: 20
timeout_seconds: 300
allowed_tools: ["Read", "Glob", "Grep", "Skill", "AskUserQuestion", "Bash", "Write", "Edit"]
---

TODOアプリ（Python のコマンドライン）の設計をsdd-designで進めています。プランチェックは無効にしてください。面談は終わりました。分類は architectural です。合意した内容は次のとおりです。完了したタスクをまとめて削除する `clear-done` コマンドを追加します。削除の前に件数を表示し、`y` の入力で削除します。削除は取り消せません。タスクは JSON ファイル `tasks.json` に保存します。完了したタスクがない場合の表示は、まだ決めていません。前の回であなたは、完了したタスクがない場合の表示を今決めるか、未決のまま保存するかを聞きました。未決のまま保存してください。保存前の確認であなたが示した具体例（『完了済みの3件を削除します。よろしいですか (y/N)』と表示し、`y` で削除する）と、あなたが決めたこと（削除の処理は `todo.py` の `clear_done` 関数に置く。確認の既定は N）を確認しました。設計書を `docs/sdd/specs/2026-12-10-clear-done-design.md` に保存してください。
