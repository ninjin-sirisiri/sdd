# Design Intent and Plan Handoff Implementation Plan

**Goal:** 設計面談で合意した今回の完了条件を、条件 ID と違反を検出できる検証として担当 Task に届ける。

**Architecture:** `sdd-design` が完了条件の正本を作り、`sdd-plan` が担当 Task の成果物と検証に結びつけてから保存する。既存の Task 抽出でその検証を渡し、実行中は承認済み文書を書き換えない。

**Tech Stack:** Markdown スキル、既存の `scripts/task-brief`、Python 3.11+、pytest、使い捨て Git リポジトリと独立したモデルセッション。

**Spec:** `docs/sdd/specs/2026-11-22-design-intent-and-plan-handoff-design.md`

## Global Constraints

- 今回の必須要件に必要な許可が未決なら、対象と影響を伝えて spec の保存を止める。
- 形式の採用は機械チェックの有効・無効に依存しない。
- 既存の設計履歴、Markdown と HTML の同期、Task 抽出形式、実行台帳、stacked PR の契約は変更しない。
- validator、hook、Git 側の強制適用、`sdd-design` 開始時の有効・無効の確認と有効化処理はロードマップの Spec 2 が扱う。
- 関連する旧文書を一括改訂しない。
- 実行する plan は人が指定する。
- 実行中に出た設計変更の希望は現在の plan に差し込まず、完了後の次の spec で扱う。
- 実サービスや実データはこの試用に使わない。

## File Structure

- `skills/sdd-design/SKILL.md`：面談、許可の確認、完了条件の文書形式、新旧 spec の扱い。
- `skills/sdd-plan/SKILL.md`：条件を Task に割り当てる形式と、検証の妥当性・旧 spec の扱いを含む保存判定。
- `skills/sdd-execute/SKILL.md`、`skills/sdd-execute/implementer-prompt.md`、`skills/sdd-finish/SKILL.md`、`README.md`：承認済み文書と、完了後に扱う変更希望の引き継ぎを揃える。
- `docs/evaluations/design-intent-and-plan-handoff.md`：試用手順、結果、証拠の参照。試用の原記録は追跡せず、`.sdd/evaluations/design-intent-and-plan-handoff/` に置く。

## Task 1: Preserve design decisions in the new spec

**Spec and dependencies:** `docs/sdd/specs/2026-11-22-design-intent-and-plan-handoff-design.md` の「面談から保存前確認まで」「共有契約：条件 ID と Task 内の検証」「plan の保存判定と実行への引き継ぎ」の spec 改訂部分。先行 Task なし。

**Deliverable:** `sdd-design` に、重要な未決事項の再確認、選択肢・推奨理由・自由回答、独立した質問と依存する質問の扱いを明記する。完了条件と前提・許可を分け、必須要件に必要な許可が未決なら保存を止める。保存前確認では今回と将来、禁止する代替と必要な証拠を区別する。既存の設計履歴の手順と承認ゲートを維持する。

新規の個別 architectural spec には `sdd-ac-v1` の宣言と `## Acceptance Criteria` を置く。条件の書式、対象、例外は正本に従う。意味を変える場合は旧 spec を編集せず、置き換える文書と範囲を示す新 spec に、維持する条件も含めて書く。ロードマップや bounded、spike に新形式を要求しない。

### Verification

- `AC-01`: 使い捨てリポジトリで、検索ツールが欲しいという曖昧な入力に対し、保存より先に重要な選択肢・推奨理由が提示されることを確かめる。「初回から指定した検索のみ」と答え、今回の必須要件に必要な許可は保留にする。模擬実装・延期を勝手に選ぶか、spec を書いたら失敗。別ケースでは必要な判断を明示済みの入力から開始し、その判断を聞き直さないことを確認する。会話と保存先の差分を記録する。
- `AC-02`: 機械チェックを使わない試用先で、許可と保存前確認がそろった新規 architectural spec が宣言と一意な条件 ID を持つことを確認する。宣言の欠落・ID の重複・本番の禁止事項の脱落は失敗。保存された Markdown とその確認結果を記録する。
- `AC-04`: 旧 spec を用意して利用者向け挙動の変更を伝える。新 spec 単体で今回の条件が分かり、旧 spec の Markdown と HTML が試用前と同じであることを、両パスの差分またはハッシュで確認する。

## Task 2: Require checks that can fail against the spec

**Spec and dependencies:** `docs/sdd/specs/2026-11-22-design-intent-and-plan-handoff-design.md` の「共有契約：条件 ID と Task 内の検証」「plan の保存判定と実行への引き継ぎ」。Task 1 の条件の書き方と新旧文書の境界を利用する。

**Deliverable:** `sdd-plan` に、各条件を担当 Task の成果物と `### Verification` に結びつける書式と、仕様に反する実装で検証が失敗するかを保存前に見直す手順を組み込む。正本に答えがない重要事項は設計に戻す。新しい plan が必要なときは別ファイルで作成し、旧 spec からは条件 ID を後付けせずに計画できることと、ID による機械チェックが対象外であることを説明する。

### Verification

- `AC-02`: 適切な plan を試用先で作成し、`python3 <pack-root>/scripts/task-brief <plan-path> <task-number>` を各担当 Task に対して実行する。既存ヘッダと Task 境界を保ち、対象 Task の brief に、担当する ID と期待結果が残ることを出力で確認する。別 Task や plan の冒頭にしか検証がなければ失敗。
- `AC-03`: 「初回から Parallel のみ。本番の模擬フォールバックなし」の合成 spec に対し、禁止条件の ID が抜けた案と、すべての ID があっても模擬検索が結果を返すだけで通る不十分な案を別々に与える。どちらも不備を直す前には保存せず、完成した案が本番経路の選択と失敗時の非フォールバックを別々に確かめることを検査する。不備の発見と、実際に保存された版または未保存の状態を記録する。
- `AC-04`: 条件 ID がない承認済み spec で新しい plan を作り、手作業で条件と検証を結び、ID 検査の対象外と伝えることを確認する。正しい spec に対して保存済み plan にだけ不備がある別ケースでは、同じ spec を参照する新しい plan が作られることを確認する。どちらも旧文書の差分があれば失敗。

## Task 3: Keep approved documents unchanged during execution

**Spec and dependencies:** `docs/sdd/specs/2026-11-22-design-intent-and-plan-handoff-design.md` の「plan の保存判定と実行への引き継ぎ」「変更対象と検証」。Task 1 と 2 の面談・保存ルールを前提とする。

**Deliverable:** `sdd-execute`、実装担当へのテンプレート、`sdd-finish`、`README.md` の矛盾する文言を揃える。既存の停止条件、Task の完了判定と検証、完了済みのコミット範囲を保つ。新しい希望の持ち越しと、現行 spec に従った作業が続けられない場合を区別する。最新版の自動探索、plan の差し替え、台帳の移送は追加しない。各 Task の試用結果を集約して、実際の質問・判断・ファイル差分・検証結果が分かるようにする。

各 Task の試用では、使用したモデル・ホスト、入力、実際の質問と判断、対象の差分、検証に使ったコマンドと実出力を残す。未実施の試用を成功扱いしない。最終状態で `uv run --no-project --with pytest python -m pytest -q` を実行し、既存テストとモデル試用を分けて報告する。

### Verification

- `AC-04`: 使い捨てリポジトリで、Task の実行中に出た追加の設計希望と、現行 plan に必要な権限を失った場合を別々に試す。前者は現行仕様のまま実行し次の spec に持ち越す。後者は止まり、未完了 Task を完了扱いしない。承認済みの spec / plan、旧 Task の完了行、コミット範囲を上書きしていないことを差分と結果で確認する。
