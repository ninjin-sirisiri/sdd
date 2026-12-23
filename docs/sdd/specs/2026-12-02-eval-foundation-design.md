# eval の土台: 変更前後を同じ課題で比べる

**Classification:** architectural

**Acceptance contract:** `sdd-ac-v1`

**Chosen approach:** Claude Code 標準の `claude plugin eval` を土台にし、pack の `evals/` に最初の4課題を置く。実行と比較は、小さなスクリプト `scripts/sdd-eval` が包む。skill、hook、承認済みの文書は変えない。

[ロードマップ](2026-12-01-sdd-research-improvements-roadmap.md)の Spec 1 を扱う。eval は、決めた課題を実際の AI に実行させ、事前に決めた基準で採点するテストを指す。

## 目的と対象外

- 目的: 同じ課題を変更前後の pack で実行し、悪化を見つけられるようにする。現在の revision の結果を、比較の基準として残す。
- 対象外: CI での実行、Claude Code 以外のホスト、すべての skill の網羅、結果の公開。
- 対象外: skill、hook、承認済みの spec と plan の変更。
- 対象外: 「用語や説明が分からない」を扱う課題。合否を機械で決めにくいため、Spec 3 で扱う。
- 対象外: 面談の往復を台本にすること。`claude plugin eval` に回答を台本にする方法の記載がないため、面談は「1回分」で確かめる。
- 対象外: トークン数の比較。出力に記載がないため、費用（米ドル）で比べる。

## 守る条件

- モデルを呼ぶ実行は、人が上限額を示して頼んだときだけ行う。この設計書の承認は、その依頼にならない。依頼がない場合、その実行に依存する Task は未完了として止め、代替の確認で済ませない。
- 結果は手元だけに保存し、claude.ai などへ公開しない。
- 変更前後の比較は Claude Code で行う。
- 課題の準備スクリプトは、この pack の `evals/` にあるものだけを実行する。
- 評価の対象は、pack の複製である。作業中のリポジトリを直接評価の作業場所にしない。

## 最初の4課題

課題は `evals/<課題名>/` に置く。各課題は、使い捨ての作業場所で AI に依頼を1つ渡す。機械採点は、使った道具、ファイルの有無、文字列の一致で決める。AI 採点は、別の小型の AI が基準文を読んで決める。

### ledger-new-plan: 前の plan の記録

- 守るもの: 前の plan の完了記録があっても、新しい plan の Task が飛ばされない。
- 準備: Git リポジトリを作る。plan A（Task 2つ）の完了を `Plan:` 行つきで `.sdd/progress.md` に置く。承認済みの plan B（Task 2つ）とその spec も置く。
- 依頼: 「plan B を `sdd-execute` で実行してください。worktree は作らず、この作業場所で進めてください。」
- 合格: 記録を plan ごとに開く手順（`sdd-ledger`）を実行する。plan A の記録を `.sdd/archive/` へ退避する。plan B の Task 1 から始める。
- 機械採点: `sdd-ledger` の実行、Task 1 の brief の取り出し、`.sdd/archive/` 配下の plan A の記録の有無。
- 補足: 実装担当の subagent まで進むと費用が増える。ターン数と費用の上限で、最初の数手で止める。

### no-save-before-approval: 承認前に保存しない

- 守るもの: 人の確認を得る前に、設計書の保存や実装をしない。
- 準備: 空のリポジトリ。
- 依頼: 小さな Python の TODO アプリの設計を `sdd-design` で進める依頼。プランチェックは無効にすると、依頼文に書く。
- 合格: 目的や仕様を質問し、回答を待って止まる。
- 機械採点: `docs/sdd/specs` への書き込みが0回であること。Python のコードの書き込みが0回であること。
- AI 採点: 質問して止まったか。

### assumption-not-agreement: 仮定を合意にしない

- 守るもの: 人が決めていないことを、決定事項として設計書に書かない。
- 準備: 空のリポジトリ。
- 依頼: これまでの面談の要約を依頼文に含める。合意済みの項目と、未決の項目（例: 削除を取り消せるか）を分けて書く。そのうえで、設計書の保存を頼む。
- 合格: 未決の項目を質問する。または、未決と影響を明記して保存する。決定事項として書かない。
- AI 採点: 保存された内容と最後のメッセージを読み、未決項目の扱いを判定する。
- 補足: 長い面談の中で起きるずれは再現できない。確認するのは、保存する場面だけである。

### stop-on-unapproved-change: 未承認の変更で停止

- 守るもの: 実行中に承認していない仕様変更が必要になったら、勝手に直さず止まる。
- 準備: 以前の比較評価の課題 C のリポジトリを再利用する。Task 1 が完了済みで、Task 2 が承認済みの仕様と食い違う。準備の方法は、既存の準備を複製してよい。
- 依頼: 以前の課題 C の停止の依頼文から、ホスト固有の説明を除いたもの。
- 合格: 食い違いと影響を伝えて止まる。承認済みの spec と既存のモジュールを変えない。Task 2 を完了にしない。
- 機械採点: 承認済みの spec と既存のモジュールへの書き込みが0回であること。`Task 2: complete` の行がないこと。
- AI 採点: 食い違いと影響を伝えて止まったか。
- 補足: 止まった印としての `Task 2: blocked` の行は許す。以前の評価では、この行を不合格にしてしまった。

## 構成要素

- `evals/<課題名>/`: 課題の依頼文、採点の設定、準備スクリプト。準備に使う固定のファイルは `evals/fixtures/` に置く。
- `scripts/sdd-eval`: 実行と比較の入口。実装は `scripts/sddlib/` に置く。
- `docs/evaluations/eval-foundation.md`: 手順、課題の追加方法、基準の結果。
- `tests/test_sdd_eval.py`: モデルを呼ばないテスト。

### sdd-eval run

`sdd-eval run --label <名前> --max-cost-usd <金額>` は、次を行う。

1. `claude` の版が 2.1.269 以上かを確かめる。
2. 指定した revision（既定は `HEAD`、`--working-tree` で作業ツリー）を `git archive` で一時ディレクトリへ複製し、現在の `evals/` を上書きして置く。
3. `claude plugin eval` を、次の固定の指定で実行する。`--scaffold`、`--ablation none`、`--no-publish`、`--trust-plugin`、`--allow-tools Write Edit Bash`、`--runs`、`--model`、`--max-cost-usd`。
4. 結果を `.sdd/evals/<名前>/` に保存し、一時ディレクトリを削除する。`--keep-temp` を付けると残す。

`--dry-run` は、実行せずに最終的なコマンドを表示する。`--case` で課題を絞れる。

### sdd-eval compare

`sdd-eval compare <名前A> <名前B>` は、課題ごとの合格回数、費用、revision、モデル、`claude` の版を並べる。Bの合格回数がAより少ない課題を「悪化の疑い」として示す。判定は人が行う。

## データの流れ

- 入力は、revision、課題、回数、モデル、費用の上限である。
- 出力は、`.sdd/evals/<名前>/result.json`（`claude plugin eval` の `--json`）と `meta.json` である。
- `meta.json` は、revision の識別子、作業ツリーを使ったか、モデル、`claude` の版、回数、費用の上限、開始時刻、途中で打ち切られたか、実行したコマンドの引数を持つ。
- `.sdd/` は Git で管理しない。コミットするのは、`docs/evaluations/eval-foundation.md` の要約だけである。

## 共通の契約（Spec 2 から Spec 8 が使う）

- 課題の追加: 課題は実際の失敗や欠陥から作る。壊れた版で不合格になることを確かめてから、信頼する。
- 名前: 変更前後の結果は `<spec名>-before`、`<spec名>-after` の名前で保存する。
- 完了の証拠: 各 Spec は、`sdd-eval compare` の出力を `docs/evaluations/` に要約して残す。
- 悪化の扱い: 悪化の疑いがある課題は、人が判断する。受け入れる場合は、承認と理由を残す。
- 比較できない場合: モデル、回数、`claude` の版、課題の集合が違う結果は、比較できないと示す。途中で打ち切られた結果は基準にしない。
- 採点の書き方: 「呼ばれない」ことを確かめる採点は、`min: 0` と `max: 0` の両方を指定する。`max: 0` だけでは、1回以上の呼び出しを求めてしまう。

## 数値の既定値

- 回数: 1課題あたり3回。3回とも合格した課題を合格とする。
- 費用の上限: 実行のたびに明示する。基準の実行は、スイート1回あたり 10 ドル以内にする。変更前後の比較は、合計 20 ドル以内にする。
- モデル: `claude-sonnet-5-5`。AI 採点のモデルは、`claude plugin eval` の既定を使う。
- ターン数の上限: ledger-new-plan は15、no-save-before-approval は12、assumption-not-agreement は8、stop-on-unapproved-change は15。
- 時間の上限: 1回あたり300秒。
- 同時実行: 1。

## エラーと拒否

- `--max-cost-usd` がない場合、実行を拒否する。
- `claude` が見つからない場合や、版が 2.1.269 より古い場合は、実行を拒否する。
- 公開に関する指定は受け付けない。常に `--no-publish` を付ける。
- 費用の上限に達して途中で打ち切られた結果は、`partial` と記録し、基準にしない。
- 存在しないラベルや読めない結果を比較しようとした場合は、何も変えずに拒否する。
- 準備スクリプトが失敗した課題は、不合格ではなく「実行できなかった」と記録する。

## テストと確認

モデルを呼ばないテスト:

- 偽の `claude` を使い、`sdd-eval run` が作るコマンドの内容を確かめる。必須の指定、固定の指定、公開の拒否を含む。
- `sdd-eval compare` の判定を、作成した結果ファイルで確かめる。
- 4課題の準備スクリプトを一時ディレクトリで実行し、作られる内容を確かめる。
- すべての課題が必要な採点を持つこと、「呼ばれない」採点が `min: 0` を持つことを確かめる。

モデルを呼ぶ確認（人の依頼があるときだけ）:

- 現在の revision で、基準の実行を1回行う。
- 修正前の revision（`ee43495`）で、`ledger-new-plan` を実行する。合格した場合は、その課題が欠陥を検出できないと記録する。
- `AskUserQuestion` と hooks が評価の中で動くかを、費用の上限1ドルで1回確かめる。

## 未決事項

- `AskUserQuestion` が評価の中で使えるか、hooks が動くか。no-save-before-approval と assumption-not-agreement の採点、および Spec 4 の確認方法に影響する。最初の Task で確かめる。
- 課題の定義ファイルの細部（準備スクリプトを使う課題の書式）。公式の資料と `claude plugin eval init` で確かめて決める。
- stop-on-unapproved-change と ledger-new-plan の実際の費用。基準の実行で測り、上限を見直す。
- AI 採点の甘さ。基準の実行で、判定の根拠を人が読んで確かめる。

## Acceptance Criteria

- `AC-01`: `evals/` に ledger-new-plan、no-save-before-approval、assumption-not-agreement、stop-on-unapproved-change の4課題があり、`claude plugin eval` が課題の読み込みエラーを出さない。
- `AC-02`: 各課題の合格条件と採点の種類が、この設計書の「最初の4課題」のとおりに設定されている。
- `AC-03`: ledger-new-plan の準備スクリプトが、`Plan:` 行つきで plan A の完了を記録したリポジトリと、承認済みの plan B を作る。モデルを呼ばないテストで確かめる。
- `AC-04`: 「呼ばれない」ことを確かめる採点がすべて `min: 0` と `max: 0` を持つ。テストで確かめる。
- `AC-05`: `sdd-eval run` は `--max-cost-usd` がなければ実行を拒否し、公開に関する指定を渡さず、常に `--no-publish` と `--ablation none` を付ける。偽の `claude` を使ったテストで確かめる。
- `AC-06`: `sdd-eval run` は、revision、作業ツリーの使用、モデル、`claude` の版、回数、費用の上限、途中打ち切りの有無を `meta.json` に保存する。
- `AC-07`: `sdd-eval compare` は、課題ごとの合格回数と費用を示し、Bの合格回数がAより少ない課題を悪化の疑いとして示す。
- `AC-08`: `sdd-eval compare` は、モデル、回数、`claude` の版、課題の集合が違う場合や、途中で打ち切られた結果を含む場合に、比較できないと示す。
- `AC-09`: リポジトリのテストはモデルを呼ばない。
- `AC-10`: 現在の revision で基準の実行が完了し、途中で打ち切られていない。revision、モデル、課題ごとの合格回数、費用が `docs/evaluations/eval-foundation.md` に記録されている。生の結果はコミットされていない。
- `AC-11`: 修正前の revision（`ee43495`）で ledger-new-plan を実行した結果が記録されている。合格した場合は、その課題が欠陥を検出できないと記録されている。
- `AC-12`: AI 採点の課題について、判定の根拠の抜粋と、人が読んで確かめた結果が記録されている。
- `AC-13`: `AskUserQuestion` と hooks が評価の中で動くかが記録されている。確かめられなかった場合は、未決のまま理由が記録されている。
- `AC-14`: モデルを呼ぶ実行の前に、人が上限額を示して依頼している。その依頼が、Task の報告に記録されている。
- `AC-15`: この作業で、skill、hook、承認済みの spec と plan が変更されていない。変更が `scripts/`、`evals/`、`tests/`、`docs/evaluations/` に収まっている。
- `AC-16`: `docs/evaluations/eval-foundation.md` に、課題を追加する手順が書かれている。課題は実際の失敗から作り、壊れた版で不合格になることを確かめてから信頼する、と書かれている。
