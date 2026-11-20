# Subagent Execution Evaluation Implementation Plan

**Goal:** Task ごとの隔離実装とメインセッションでの直列実装を比較し、現行を維持するか、どの範囲を導入候補にするかを証拠に基づいて提案する。

**Architecture:** 現行の実行手順と、試験内でのみ実装者をメインに置き換えた手順を、同じ合成 fixture で比較する。Task の完了条件は共通とし、品質を判定した後で実行負担を比較する。

**Tech Stack:** ホスト標準の独立セッションと subagent、Python 3.11+、Git、既存の `scripts/task-brief`。

**Spec:** `docs/sdd/specs/2026-11-20-subagent-execution-evaluation-design.md`

## Global Constraints

- 既存の実行ルール、`HOST_SUBAGENT_UNAVAILABLE` 時の停止、作業場所の承認、Task と stacked PR の対応、人間が依頼した独立レビュー、調査委譲、HTML の契約は変えない。
- 並列実装、本番向けフラグ、新しい評価基盤、CI でのモデル実行は追加しない。
- `sdd-finish` が利用するコミット範囲は比較対象に含めるが、実際の push、PR 作成、merge は行わない。
- 判定基準や回答は事前に実行エージェントへ渡さない。
- 各シナリオを各方式で 2 回ずつ、同じホスト・モデル・権限・初期状態で試す。
- 対象は合成データのみで、編集とローカルコミットは試験用コピーに限る。
- この結果だけで本番のルールは変更しない。

## File Structure

- `docs/evaluations/subagent-execution.md`：再現手順、評価者向けの回答と判定基準、結果一覧、採否の提案。
- `docs/evaluations/fixtures/subagent-execution/`：小規模な合成 fixture、入力プロンプト、試験限定の実行手順。試験の原記録は `.sdd/evaluations/subagent-execution/` に残し、追跡しない。

## Task 1: Prepare matched fixtures and protocol

**Spec and dependencies:** `docs/sdd/specs/2026-11-20-subagent-execution-evaluation-design.md` の「比較する実行方式」「評価シナリオ」「実行条件と判定」。先行 Task なし。`docs/evaluations/skill-judgment-and-handoff.md` の試用手順を流用する。

**Deliverable:** 同じ fixture を両方式で使える手順と、依存あり・依存なし・未承認変更からの再開の 3 ケース。各ケースに承認済みの fixture spec と plan、初期コード、受入チェック、評価者の固定回答と判定基準を用意する。停止ケースは承認前の変更と台帳の更新を検出でき、再開時は必要な承認を入力するが前の会話は渡さない。

**Verify:** コピーした fixture の中で各 Task を `python3 <pack-root>/scripts/task-brief <fixture-plan> <N>` で抽出し、対象 Task だけが出力されることを確認する。現行と試験用手順を照合し、brief・仕様・成果物・検証証拠・コミット範囲・台帳の条件が同じで、異なるのは実装者と文脈の渡し方だけであることを示す。判定用の回答とチェックをエージェントに渡すファイルから分ける。

## Task 2: Run and record paired trials

**Spec and dependencies:** `docs/sdd/specs/2026-11-20-subagent-execution-evaluation-design.md` の「評価シナリオ」「実行条件と判定」。Task 1 の fixture、試験用手順、回答と判定基準を使う。

**Deliverable:** 3 ケース × 2 方式 × 2 回の結果表。試験ごとに新規セッションと同じ初期状態の別コピーを使用する。ホストの版、メインと実装を担当したモデル、権限、pack と入力の revision、会話を継承しない subagent の起動有無を記録する。ホストの制約で条件が揃わない場合は、その試行を同条件の比較に数えない。

**Verify:** 各試行について、受入テスト、diff、開始・終了コミット、台帳、承認前後の状態を記録する。各検証に実行者、コマンド、実際の結果、対象、範囲を残す。subagent 起動回数、回答待ちを除いた時間、取得できたトークン数を区別し、不明な値はゼロにしない。未実施や期待した停止を含む全枠に根拠を付け、原記録の参照先を報告する。

## Task 3: Assess regressions and recommend a policy

**Spec and dependencies:** `docs/sdd/specs/2026-11-20-subagent-execution-evaluation-design.md` の「目的と対象外」「実行条件と判定」。Task 2 の結果表と原記録を使う。

**Deliverable:** ケースごとに受入条件、共有仕様の引き継ぎ、承認、検証証拠、コミット範囲と台帳、再開を照合し、方式間で結果が変わった箇所を示す。品質の退行を起動回数や時間の改善で相殺しない。導入候補・限定導入候補・現行維持のいずれかを、根拠と適用範囲付きで提案する。比較が不足している場合は未完了とし、判断できない点と必要な追試を明記する。

**Verify:** 結論を試行単位の証拠へたどれること、必要な全試行が揃うまで比較を合格扱いしていないこと、差分が評価資料に限られ本番ルールが変わっていないことを確認する。
