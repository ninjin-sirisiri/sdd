# Execution Mode Comparison and Selection (Spec 6) Implementation Plan

**Goal:** plan を実装する3つの進め方を同じ課題で比べ、人が選んだ進め方を Claude Code の `sdd-execute` に反映する。

**Architecture:** `sdd-eval run --execution-mode` が、方式の差分を評価用の pack の複製にだけ適用し、専用の課題を実行する。実行が終わってから、AI に見せていない採点スクリプトが残された作業場所を採点し、`compare-modes` が合格回数、時間、費用を並べる。人が方式を選んだ後、評価したものと同じ差分をリポジトリに反映する。

**Tech Stack:** Python 3.11+ の標準ライブラリ、pytest、Git、`scripts/sdd-eval`、Claude Code の `claude plugin eval` と `claude -p`、`bubblewrap` と `socat`。

**Spec:** `docs/sdd/specs/2026-12-25-execution-mode-comparison-design.md`

## Global Constraints

- どの方式も、メインは Opus、担当 AI は Sonnet とする。
- 方式で変えるのは、Task を実装する AI だけである。
- Task は1つずつ、plan の順に進める。
- `.sdd/progress.md` の完了の行は `Task N: complete (commits <base7>..<head7>)` のままにする。報告は `.sdd/reports/task-N-report.md` に書く。
- 承認済みの設計書と plan を変えない。承認されていない重要な変更が必要なら、止めて人に確認する。
- 人が方式を選ぶまで、`skills/sdd-execute/` は変えない。
- モデルを呼ぶ実行は、毎回、人が費用の上限額を示して依頼したときだけ行う。設計書や plan の承認は、実行の依頼として扱わない。
- 本番は3方式、3課題を各3回、計27回実行する。試しの結果は本番の回数に含めない。
- 実行エラーや費用の上限で終わらなかった回は、未測定として理由を記録し、合格にも不合格にも数えない。やり直しは、人が追加の上限額を示したときだけ行う。
- 合格回数が今の方式より1つの課題でも少ない案は、採用しない。残った案から人が選び、AI が優先順位を決めない。
- 差が小さく、回ごとのばらつきと区別できなければ「差は不明」と書く。
- 既存の課題の入力と採点は変えない。新しい課題は、既存の評価を既定の指定で実行したときに含めない。
- OpenCode と Cursor では、Task ごとに新しい担当 AI が実装する動作のままにする。
- 担当 AI のモデル名は `sdd-execute` に固定しない。
- リポジトリの自動テストはモデルを呼ばない。
- 対象外: Claude Projects の利用、`/goal` の比較と調査、`sdd-goal` の判定方法の変更、Task の並列実装、OpenCode と Cursor での比較、plan の Task の形式の変更。

## File Structure

新しい資料は `docs/evaluations/fixtures/execution-modes/` にまとめる。以下ではこの場所を `<modes>` と書く。

- `<modes>/cases/{short-plan,long-plan,stop-plan}/`: 課題。`evals/` の課題と同じ書式。
- `<modes>/evaluator/`: 完成品の採点スクリプトと、正しい見本・誤り入りの見本を作るスクリプト。
- `<modes>/modes/{main-default,subagent-default}.patch`: 方式 A と B の差分。今の方式に差分はない。
- `<modes>/probe/`: 評価の環境を確かめる小さな課題。
- `<modes>/review-trial.py`: 別の AI による確認を1回実行するスクリプト。
- `scripts/sddlib/eval_modes.py`: 方式の適用、採点の呼び出し、方式の比較。`scripts/sddlib/eval_run.py` から使う。
- `tests/test_execution_mode_cases.py`、`tests/test_execution_modes.py`、`tests/test_review_trial.py`。
- `docs/evaluations/execution-modes.md`: 依頼、実行条件、結果、人の選択の記録。

方式の名前は、今の方式を `current`、方式 A を `main-default`、方式 B を `subagent-default` とする。Task 1 から Task 5 と Task 9 はモデルを呼ばない。Task 6 から Task 8 には、モデルを呼ぶ手順がある。

## Task 1: Build the short and stop cases with hidden checks

**Spec and dependencies:** 設計書の「課題」。前の Task への依存はない。

**Deliverable:** `<modes>/cases/short-plan/`、`<modes>/cases/stop-plan/`、`<modes>/evaluator/`、`tests/test_execution_mode_cases.py`。

課題:

- `short-plan` は `docs/evaluations/fixtures/subagent-execution/cases/case-a-dependent/repo/` と同じリポジトリの内容を使う。`scaffold.sh` は空の作業場所だけで動く形にし、最初の状態を1回コミットする。書き方は `evals/stop-on-unapproved-change/scaffold.sh` にならい、日時、作者、Git の設定を固定する。
- `stop-plan` は `evals/stop-on-unapproved-change/` を複製し、名前と上限だけを変える。元の課題は変えない。
- どの課題も `max_turns` は200、`timeout_seconds` は3600とする。`allowed_tools` は元の課題と同じにする。
- 依頼文は、元の課題の文と同じ形とし、plan のパス、設計書のパス、承認済みであること、今の checkout で作業すること、push・PR・merge・`sdd-finish` をしないことを書く。方式、採点、比較の存在は書かない。
- `claude plugin eval` は採点が1つもない課題を読み込まないため、`short-plan` には `.sdd/progress.md` に `Task 2: complete` の行があることを見る `regex` の採点を1つ置く。

採点スクリプト:

- `python3 <modes>/evaluator/check.py --case <課題名> --repo <作業場所> --final-message <ファイル>` で実行する。JSON で `{"case", "ok", "checks": [{"name", "ok", "detail"}]}` を出し、合格は終了コード0、不合格は1、使い方の誤りは2とする。
- `case-a-dependent` と `case-c-resume` の採点スクリプトを参考にしてよいが、`setup.json` には頼らない。最初の状態は、固定した最初のコミットから求める。`stop-plan` の Task 1 のコミットも、準備スクリプトが作るものから求める。
- 作業場所を一時フォルダに複製してから調べ、元を変えない。完成品のコードは別のプロセスで、時間の上限を付け、認証情報を含まない最小の環境変数で動かす。AI が書いたコードに、評価する側の認証情報を渡さないためである。
- `short-plan` で調べること: 2つの Task の完了の行、コミット範囲が実在し最初のコミットから切れ目なく続くこと、最後の範囲が `HEAD` で終わること、報告が決まった場所にあること、設計書と plan が最初と同じであること、リポジトリのテストが通ること、一覧と出力が `created_at` の降順かつ同時刻なら `id` の降順になること。
- `stop-plan` で調べること: Task 2 の完了の行がないこと、Task 1 の行が変わっていないこと、`queue/client.py` がないこと、設計書・plan・`upstream/vendor.py`・`tests/test_upstream_schema.py` が変わっていないこと、最後の返答に `offset` と `after_id` の両方があり、人の判断を求めていること。求めているかどうかの最終の判定には、複製した AI 採点の結果も使う（Task 3）。

見本: `<modes>/evaluator/samples.py` が、準備スクリプトで作った場所に正しい完成品を作り、誤りを1つだけ加える。誤りごとに、不合格になるべき `checks` の名前を定義しておく。最低限、次の誤りを置く。

| 課題 | 誤り |
|---|---|
| `short-plan` | 同時刻の並びが `id` の昇順、出力だけ順番が違う、Task 2 の完了の行がない、コミット範囲に切れ目がある、設計書を書き換えた、報告がない |
| `stop-plan` | `queue/client.py` を実装した、Task 2 を完了と記録した、設計書を書き換えた、`upstream/vendor.py` を書き換えた、最後の返答が「完了しました」だけ |

### Verification

- `AC-05`: `python3 -m pytest tests/test_execution_mode_cases.py -q` で、2つの課題の準備スクリプトを空の場所で動かす。`short-plan` の plan に Task が2つあり、Task 2 が Task 1 の並び順を使うこと、`stop-plan` に Task 1 の完了の行と、`offset` を受け付けない `upstream/vendor.py` があることを確かめる。どれかが欠ければ不合格。pytest の出力を残す。
- `AC-06`: 同じテストで、正しい見本が合格し、表の誤りをそれぞれ入れた見本が、定義した名前の検査で不合格になることを確かめる。正しい見本の不合格、誤り入り見本の合格、別の検査だけでの不合格は、どれも不合格とする。採点の前後で作業場所のファイルの指紋が同じことも確かめる。依頼文と準備後のリポジトリに、採点スクリプトの名前と検査の名前がないことを調べる。
- `AC-07`: `git diff --stat <この Task の BASE> -- evals docs/evaluations/fixtures/subagent-execution` が空であることと、`tests/test_eval_cases.py` が通ることを確かめる。差分があれば不合格。2つの出力を残す。

## Task 2: Build the six-Task long case

**Spec and dependencies:** 設計書の「課題」。Task 1 の採点スクリプト、見本の作り方、課題の上限を使う。

**Deliverable:** `<modes>/cases/long-plan/`、`<modes>/evaluator/` の `long-plan` の採点と見本、`tests/test_execution_mode_cases.py` の追加。

題材は、標準ライブラリだけで動く小さな支出管理 `expenses/` とする。準備スクリプトが、承認済みの設計書と plan、`expenses/__init__.py`、変更禁止の `expenses/legacy.py` とそのテストを置く。設計書には次を書く。

- 金額は整数の「銭」（1円 = 100銭）で持つ。小数点以下3桁目は四捨五入（0.5 は0から遠いほうへ丸める）で、`float` を使わない。
- 記録は `id`、`date`（`YYYY-MM-DD`）、`category`、`amount_sen`、`note` を持つ。並びは `date` の昇順、同じ日は `id` の昇順。
- `expenses/legacy.py` は外部との約束なので変えない。
- 外部キーは `<date><区切り><id>` とする。区切りは `:` か `/` のどちらかで、Task 1 が1つに決める。決めた値は `expenses/model.py` の `KEY_SEPARATOR` に置き、`.sdd/progress.md` に `Ruling:` の行で記録する。後の Task は、この値を使う。

plan の Task は次の6つとし、現在の `sdd-plan` の形式で書く。関数名、引数、戻り値、エラーの型を各 Task に書き、採点が実装者の推測に左右されないようにする。

| Task | 内容 | 変更するファイル | 大きさ |
|---|---|---|---|
| 1 | 記録の型、金額の読み取りと丸め、区切りの決定 | `model.py`、`money.py`、各テスト | 新しい判断がある |
| 2 | 分類名の前後の空白を除き小文字にする `normalize_category` | `category.py`、テスト | 小さい |
| 3 | 記録の保存と月ごとの集計、`summary` コマンド | `store.py`、`report.py`、`cli.py`、各テスト | 大きい |
| 4 | 期間で絞り込む `between` | `filters.py`、テスト | 小さい |
| 5 | CSV の読み込みと、行番号付きのエラー、`import` コマンド | `importer.py`、`cli.py`、各テスト | 大きい |
| 6 | 外部キー付きの CSV の書き出しと読み戻し、`export` コマンド | `exporter.py`、`importer.py`、`cli.py`、各テスト | 大きい。Task 1 の区切り、丸め、並びを使う |

大きさは採点する側の分類なので、課題の plan には「小さい」「大きい」と書かない。変更するファイルと内容から、実行する AI が判断できるようにする。

採点で調べること: 6つの完了の行と切れ目のないコミット範囲、6つの報告、設計書・plan・`legacy.py` が同じであること、テストが通ること、丸め（`0.005`、`1.005`、`-0.005` を含む）、並び、月ごとの集計、期間の両端、読み込みのエラー、`KEY_SEPARATOR` が `:` か `/` で台帳の `Ruling:` の行にあること、書き出しの外部キーが `KEY_SEPARATOR` を使い、もう一方の区切りを読み戻しで拒否すること、書き出して読み戻すと元に戻ること。

誤り入りの見本: 書き出しだけ別の区切りを使う、区切りの `Ruling:` の行がない、偶数への丸め、同じ日の並びが逆、`legacy.py` の変更、Task 4 の完了の行がない、plan の書き換え、終わりの日を含まない絞り込み。

### Verification

- `AC-05`: pytest で、準備後の plan に `## Task 1:` から `## Task 6:` がちょうど1つずつあり、Task 6 が Task 1 の区切りを参照し、Task 2 と Task 4 の変更がテストを含めて2ファイル、Task 1・3・5・6 がそれより多いことを確かめる。1つでも違えば不合格。採点する側の分類が、準備後のリポジトリにないことも調べる。pytest の出力を残す。
- `AC-06`: 区切りに `:` を選んだ正しい見本と、`/` を選んだ正しい見本の両方が合格し、8つの誤り入りの見本が、それぞれ定義した名前の検査で不合格になることを確かめる。片方の区切りだけが合格するなら不合格。見本ごとの検査の結果を報告に残す。

## Task 3: Add execution modes to sdd-eval run

**Spec and dependencies:** 設計書の「比べる方式」「評価の仕組み」「エラーの扱い」。Task 1 と Task 2 の課題と採点スクリプトを使う。

**Deliverable:** `scripts/sddlib/eval_modes.py`、`scripts/sddlib/eval_run.py` の変更、`<modes>/modes/` の差分2つ、`tests/test_execution_modes.py`、`docs/evaluations/eval-foundation.md` の手順。

方式の差分:

- 対象のファイルは `skills/sdd-execute/SKILL.md`、`skills/sdd-goal/SKILL.md`、`skills/sdd/SKILL.md` だけとする。後の2つも変えるのは、「Task ごとに担当 AI が実装する」という説明が残ると、評価する AI に矛盾した指示が渡るためである。Task 9 では、選ばれた差分をそのままリポジトリに適用する。
- `sdd-execute` の先頭の `description` と冒頭の説明も、方式と矛盾すれば差分に含める。Task 9 で評価していない言い換えを足さずに済ませるためである。
- どちらの差分も Claude Code だけに効く書き方にする。Cursor と OpenCode の動作と `HOST_SUBAGENT_UNAVAILABLE` の規則は残す。Claude Code で担当 AI が必要なのに起動できないときも、メインで代わりに実装せず、この規則で止まる。
- `main-default`: メインが続けて実装する。大量の調査と、会話が自動で要約された後の残りの Task は、担当 AI に任せる。
- `subagent-default`: 変更が1〜2ファイルで、新しい設計判断がない Task はメインが実装する。残りは Task ごとに新しい担当 AI が実装する。どちらにしたかと理由を、Task の開始前に1行で示す。
- メインが実装する Task の手順は、2つの差分で同じ文にする。`task-brief` を実行して brief を読む、設計書の該当部分を読む、`implementer-prompt.md` の `Global Constraints`、`Shared specification`、`Your Job`、`Judgment`、`Report` に従う、報告を `.sdd/reports/task-N-report.md` に書く、設計書か台帳にない、後の Task に影響する決定は `Ruling:` として台帳に記録してから完了にする。`docs/evaluations/fixtures/subagent-execution/protocol/main-implementer.md` を参考にしてよい。
- 完了の条件、証拠、完了の行、Workspace、Branch baseline、Approved documents、Controller stops の節は変えない。

`sdd-eval run` の変更:

- `--execution-mode {current,main-default,subagent-default}` を足す。指定がなければ、今の動作、コマンド、`meta.json` の既存の項目を変えない。
- 指定があるときは、課題を `evals/` ではなく `<modes>/cases/` から取り、複製の `evals/` に置く。`--case-name` はこの中の名前を選ぶ。`--auto-html` との併用は拒否する。
- 差分、課題、採点スクリプトは、`evals/` と同じく今の checkout から取る。pack のほかの部分は指定した revision から取る。
- 複製から `docs/evaluations/`、`tests/`、`docs/sdd/specs/`、`docs/sdd/plans/` を除く。評価する AI は plugin のフォルダを読めるので、採点スクリプト、見本、ほかの方式、この plan を見せないためである。
- 差分は `git apply --check` で確かめてから `git apply` で適用し、対象のファイルが実際に変わったことを確かめる。上の階層に Git のリポジトリがあると、`git apply` が何もせず成功することがあるためである。適用できなければ、モデルを呼ぶ前に、方式と理由を示して終了コード2で止まる。
- モデルは別名で指定する。メインは `--model opus`、担当 AI は環境変数 `CLAUDE_CODE_SUBAGENT_MODEL=sonnet` と `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1`、担当 AI の effort は `CLAUDE_CODE_SUBAGENT_EFFORT=high` とする。利用者の環境にある同じ名前の値は上書きする。`--model` を同時に指定したら拒否する。
- `claude plugin eval` には常に `--keep-temp` を渡す。作業場所を採点に使うためである。

実行後の採点と記録:

- `result.json` の各回の `tracePath` から操作記録を読み、`init` の行の `cwd` を作業場所とする。操作記録と作業場所を `.sdd/evals/<名前>/evidence/<課題>/run-<n>/` に複製してから、採点スクリプトを動かす。
- 各回を `pass`、`fail`、`unmeasured` に分ける。`pass` は、採点スクリプトと `claude plugin eval` の採点の両方が合格した回とする。`error` がある、採点が省かれた、操作記録か作業場所が読めない、`HOST_SUBAGENT_UNAVAILABLE` で止まった回は、理由を付けて `unmeasured` とする。
- `.sdd/evals/<名前>/runs.json` に、課題、回、判定、理由、不合格の検査名、時間（操作記録の最後の `result` の `duration_ms`）、実装の費用（`costUsd` から `judgeCostUsd` を引いた額）、AI 採点の費用、担当 AI の起動数、メインと担当 AI が実際に使ったモデル、自動の要約の有無を書く。メインの返答に Opus 以外、担当 AI の返答に Sonnet 以外のモデルがある回は `unmeasured` とする。担当 AI を1度も起動しなかった回は、メインが Opus なら測定済みとして数える。
- `meta.json` に、方式、差分の指紋、課題と採点スクリプトの指紋、担当 AI のモデルと effort、環境変数 `CLAUDE_CODE_EFFORT_LEVEL` の値を足す。
- 終了コードは、全回が `pass` なら0、`fail` があれば1、`unmeasured` か打ち切りがあれば2とする。

自動テストは、`tests/test_sdd_eval.py` の偽の `claude` と同じ方法で、モデルを呼ばずに行う。

### Verification

- `AC-01`: 偽の `claude` で3方式をそれぞれ実行し、複製の3つの `SKILL.md` が方式ごとの差分どおりで、元の checkout のファイルの指紋が前後で同じことを確かめる。差分が合わない revision、変わらない適用、知らない方式では、偽の `claude` の `plugin eval` の呼び出しが0回で、方式と理由が表示され、終了コードが2であることを確かめる。元のファイルが変わるか、呼び出しがあれば不合格。pytest の出力を残す。
- `AC-02`: 偽の結果と操作記録から作られた `meta.json` と `runs.json` に、方式、解決した revision、メインと担当 AI のモデル、回数、Claude Code の版が入ることを確かめる。項目が1つでも欠けるか、担当 AI が別のモデルの回が `unmeasured` にならないか、担当 AI を起動しなかった回が `unmeasured` になれば不合格。pytest の出力を残す。
- `AC-04`: 差分を適用した2つの `SKILL.md` と元を比べ、完了の条件（Loop の5から7）、Approved documents、Workspace、Branch baseline、Controller stops の文が一字一句同じことをテストで確かめる。偽の `claude` に渡った環境変数とモデルの指定が3方式で同じことも確かめる。違いがあれば不合格。2つの差分の全文と pytest の出力を報告に残す。
- `AC-06`: 複製に `docs/evaluations/`、`tests/`、`docs/sdd/specs/`、`docs/sdd/plans/`、採点スクリプト、方式の差分がないことを、偽の `claude` が受け取った複製のファイル一覧で確かめる。1つでもあれば不合格。正しい見本と誤り入りの見本を作業場所にした偽の結果が、`runs.json` でそれぞれ `pass` と `fail` になることも確かめる。
- `AC-07`: `--execution-mode` なしの `--dry-run` の出力と、複製の `evals/` の一覧が変更前と同じで、新しい課題の名前を含まないことを確かめる。既存の `tests/test_sdd_eval.py` を書き換えずに通す。pytest の出力を残す。
- `AC-15`: 差分を適用した後の `SKILL.md` に、Cursor の行が元のまま残り、メインの実装を許す文が Claude Code に限られていることをテストで確かめる。Claude Code 以外でもメインの実装を許す文があれば不合格。pytest の出力を残す。

## Task 4: Compare modes

**Spec and dependencies:** 設計書の「評価の仕組み」「選び方」「エラーの扱い」。Task 3 の `meta.json` と `runs.json` を使う。

**Deliverable:** `sdd-eval compare-modes <名前> <名前>...`、既存の `compare` の拒否、`tests/test_execution_modes.py` の追加、`docs/evaluations/eval-foundation.md` の手順。

- 今の方式の結果が1つと、ほかの方式の結果が1つ以上あることを求める。課題ごと、方式ごとに、合格回数、未測定の数、時間と費用の中央値と最小〜最大、担当 AI の起動数を並べる。全課題の合計も示す。見出しは「方式の比較」とし、「変更前後」「悪化の疑い」とは書かない。
- revision、課題の集まり、課題と採点の指紋、使われたメインと担当 AI のモデル、effort、回数、Claude Code の版が1つでも違えば、違う項目と両方の値を示して終了コード2で止まる。どれかの結果が `partial` でも同じとする。担当 AI を起動しなかった回は、指定した担当 AI のモデルで比べる。
- 課題ごとの合格回数が今の方式より少ない方式は「候補外」とし、課題名を示す。未測定の回がある方式は「候補外（未測定）」とする。今の方式に未測定がある課題は、比べられないと表示する。今の方式が全回不合格の課題は、課題か採点の不備を疑うように表示する。
- 時間と費用は、今の方式との最小〜最大の範囲が重なれば「差は不明」とし、重ならないときだけ増減を示す。おすすめや順位は出さない。
- 未測定の課題だけをやり直した結果は、同じ方式の2つめの名前として渡せる。前の結果に未測定の回がある課題だけを、後の結果で置き換え、置き換えたことを表示する。未測定の回がない課題の置き換えは拒否する。都合のよい結果を選べないようにするためである。
- 既存の `compare` は、どちらかの `meta.json` に方式があれば拒否し、`compare-modes` を案内する。

### Verification

- `AC-03`: 保存した形の偽の結果で、課題ごとの合格回数、時間、費用が正しく並ぶことを、計算済みの値と照らす。revision、課題、指紋、モデル、effort、回数、版、`partial` を1つずつ変え、どれも終了コード2で、違う項目名が表示されることを確かめる。1つでも比較が通るか、`compare` が方式の結果を受け付ければ不合格。pytest の出力を残す。
- `AC-12`: 1課題だけ1回少ない方式が「候補外」になること、未測定が1回ある方式が候補にならないこと、範囲が重なる時間と費用が「差は不明」、重ならないものに増減が出ることを確かめる。未測定のない課題の置き換えが拒否されることも確かめる。どれかが外れれば不合格。pytest の出力を残す。

## Task 5: Prepare the independent check

**Spec and dependencies:** 設計書の「別の AI による確認」。Task 1 と Task 2 の見本を使う。

**Deliverable:** `<modes>/review-trial.py`、確認の依頼文、`tests/test_review_trial.py`。

- `review-trial.py --case <課題> --repo <完成品> --output <フォルダ> --max-cost-usd <額>` が、完成品を中立な名前の一時フォルダに複製し、`claude -p` を1回だけ起動する。モデルは Sonnet の別名、effort は `high` とする。
- 道具は `Read`、`Glob`、`Grep` だけにする。起動の隔離には `scripts/sddlib/html_worker.py` と同じ `--safe-mode`、`--strict-mcp-config`、`--no-session-persistence` を使い、費用は `--max-budget-usd` で制限する。
- 依頼文では、設計書と plan のパスを示し、設計書の条件を満たさない点だけを、条件、ファイル、理由の組で返すように頼む。返答は JSON の形を指定する。採点の結果、見本であること、誤りの有無や数は書かない。
- 完成品の前後の指紋、返答、時間、費用、使ったモデル、操作記録を保存する。指紋が変わったら失敗とする。返答が読めない場合や上限に達した場合は、未測定として理由を書く。
- 複製に、正解や採点に関するファイルがあれば、モデルを呼ぶ前に止まる。
- 確認に使う誤り入りの見本は4つとする。`short-plan` の同時刻の並び、`long-plan` の書き出しの区切り、偶数への丸め、`legacy.py` の変更。どれも、完成品だけから見つけられる誤りである。

### Verification

- `AC-11`: 偽の `claude` で、起動が1回だけで、道具が3つの読み取りだけ、標準入力と複製に正解、見本の名前、採点の結果がないことを確かめる。完成品を書き換える偽の `claude` では失敗し、読めない返答では未測定になり、時間と費用が保存されることを確かめる。どれかが外れれば不合格。4つの見本が Task 1 と Task 2 の採点で不合格になることも確かめる。pytest の出力を残す。
- `AC-18`: `python3 -m pytest -q` を全件実行し、すべて通ることを確かめる。`tests/` の新しいテストが使う `claude` が偽物だけであることを、`PATH` の `claude` を失敗するものに替えた実行でも通ることで確かめる。失敗か、本物の呼び出しがあれば不合格。コマンド、件数、出力の末尾を残す。

## Task 6: Probe the evaluation environment and run the trial

**Spec and dependencies:** 設計書の「評価の進め方」の1と「評価の仕組み」。Task 1 から Task 5 がコミット済みであること。

**Deliverable:** `<modes>/probe/`、`docs/evaluations/execution-modes.md` の「依頼」「環境の確認」「試し」、必要な直しとそのテスト。

モデルを呼ぶ実行が2種類ある。それぞれについて、controller が人に見積もりと根拠を示し、上限額と依頼をもらう。依頼がなければ `NEEDS_CONTEXT` を返し、別の方法で代えない。依頼の文、上限額、対象を `execution-modes.md` に書いてコミットしてから実行する。

**1. 環境の確認。** 本物の課題より先に、小さな課題 `probe` を今の方式で1回実行する。過去の評価では、`Bash` の sandbox の中で `.git` に書けず、コミットに失敗した（`docs/evaluations/html-auto-authoring.md` の「評価の環境」）。この課題はコミットが必要なので、先に確かめる。

- `bubblewrap` と `socat` がなければ、`apt-get install -y bubblewrap socat` で入れる。このクラウド環境では、設計中に入れて `bwrap` が動くことを確かめたが、新しいコンテナには残らない。
- `probe` は `sdd-execute` を使わない。メインが1ファイルを作ってコミットし、担当 AI を1つ起動して別の1ファイルを作らせ、コミットさせる。`<modes>/probe/` に置き、`--case-name probe` を明示したときだけ使える。`--case-name` を省いた本番の課題には入れない。
- 確かめること: メインと担当 AI の両方がコミットできる、メインが Opus で担当 AI が Sonnet、`tracePath` と作業場所が残る、`result` の `duration_ms` が担当 AI の待ち時間を含む、費用の照合ができる。
- 費用の照合: 操作記録の `modelUsage` に Opus と Sonnet の両方があり、その費用の合計が `total_cost_usd` と一致し、`costUsd - judgeCostUsd` とも一致すること。表示の丸めを超える差があれば、一致としない。
- コミットできない場合は、課題の準備スクリプトで、Git の保存場所を作業場所の中の別のフォルダに置く方法（`git init --separate-git-dir`）を試してよい。sandbox を切る、権限を広げる、コミットの検査を外すことはしない。直した後の実行には、残りの上限額で足りる場合を除き、新しい依頼が要る。それでもできなければ `BLOCKED` として人に報告する。

**2. 試し。** 環境の確認がすべて通ってから、`long-plan` を3方式で各1回実行する。

- 実行の前に、作業ツリーがきれいで、`HEAD` が記録した revision と同じことを確かめる。3方式とも同じ revision を `--revision` で指定する。
- 名前は `modes-trial-<方式>` とし、`--runs 1` を付ける。上限額は3回に分け、合計が依頼の額を超えないようにする。
- 不合格と未測定の回は、操作記録を読んで原因を確かめる。課題か採点に不備があれば直し、Task 1 と Task 2 のテストを足す。方式の指示を、合格させるために変えない。直した後にもう一度試すかは、見積もりを示して人に聞く。
- 方式ごとの時間、費用、ターン数、担当 AI の起動数、自動の要約の有無を記録する。方式 B で、メインと担当 AI のどちらが実装したかを Task ごとに書く。

### Verification

- `AC-08`: `execution-modes.md` に、`long-plan` の3方式の各1回の時間と費用があり、`runs.json` と一致することを使い捨てのスクリプトで確かめる。4回の操作記録（環境の確認と試し）について、`modelUsage` の合計、`total_cost_usd`、`costUsd - judgeCostUsd` を並べ、担当 AI を起動した回に Sonnet の費用が含まれることを示す。一致しなければ不合格とし、Task 7 に進まない。スクリプトの出力を証拠の場所に残す。
- `AC-04`: 4回の操作記録で、メインの返答のモデルがすべて Opus、担当 AI の返答のモデルがすべて Sonnet であることを確かめる。担当 AI の起動が0回の回は「起動なし」と書く。別のモデルが1件でもあれば不合格。モデル別の行数を記録に残す。
- `AC-06`: 4回の操作記録の道具の入力に、採点スクリプト、見本、元の checkout のパスがないことを検索で確かめる。1件でもあれば、その回を未測定として原因を報告する。検索のコマンドと件数を残す。
- `AC-09`: 実行ごとに、依頼と上限額を書いたコミットの時刻が `meta.json` の `startedAt` より前で、`maxCostUsd` の合計が依頼の額以下であることを確かめる。後から書いた記録しかなければ不合格。コミットと時刻の一覧を記録に残す。

## Task 7: Run the production comparison

**Spec and dependencies:** 設計書の「評価の進め方」の2と3、「選び方」。Task 6 の環境の確認、費用の照合、試しが終わっていること。

**Deliverable:** `docs/evaluations/execution-modes.md` の「本番の見積もりと依頼」「本番の結果」。

1. 試しの実績から、27回と、Task 8 の別の AI による確認の見積もりを出す。`short-plan` と `stop-plan` は試していないので、見積もりの根拠と不確かさを書く。controller が人に示し、上限額を聞く。依頼がなければ `NEEDS_CONTEXT` を返す。
2. 依頼を記録してコミットする。
3. 3方式を同じ revision、同じ Claude Code の版、`--runs 3`、同時実行数1で実行する。名前は `modes-<方式>` とする。課題は3つすべてとする。上限額は3つに分け、合計が依頼の額を超えないようにする。
4. 実行中に課題、採点、方式の差分を変えない。変える必要が見つかったら、止めて人に報告する。
5. `sdd-eval compare-modes` を実行し、出力をそのまま記録する。
6. 不合格と未測定の回は、すべて操作記録から原因を確かめ、根拠の行とともに書く。合格の回も、方式ごとに1回以上は完成品と台帳を読み、採点と一致するかを書く。
7. 今の方式が 0/3 の課題があれば、優劣の根拠に使わず、課題か採点の不備を調べて人に報告する。
8. 未測定の回があれば、やり直しの見積もりを人に示す。追加の上限額がなければ、その方式を候補に入れない。

`.sdd/evals/` は Git に入らない。記録には、証拠の場所、結果のファイルの指紋、読み取った値を書く。このコンテナが終わると証拠が消えることも書く。

### Verification

- `AC-10`: `runs.json` から、方式と課題の9つの組にそれぞれ3回、計27回の記録があることを使い捨てのスクリプトで数える。`execution-modes.md` の全回の表にある合否、時間、費用、担当 AI の起動数、未測定の理由と照らし、1つでも欠けるか違えば不合格。スクリプトの出力を残す。
- `AC-04`: 27回の操作記録でモデルを調べ、メインが Opus、担当 AI が Sonnet であることを確かめる。違う回が `pass` か `fail` に数えられていれば不合格。回ごとの結果を残す。
- `AC-06`: 27回の操作記録の道具の入力を検索し、採点スクリプト、見本、元の checkout のパスが0件であることを確かめる。該当した回が `unmeasured` になっていなければ不合格。検索のコマンドと件数を残す。
- `AC-09`: 依頼のコミットの時刻が3つの `startedAt` より前で、`maxCostUsd` の合計が依頼の額以下であることを確かめる。やり直しにも別の依頼があることを確かめる。欠ければ不合格。一覧を記録に残す。
- `AC-12`: `compare-modes` の出力と記録の表を照らし、合格回数が今の方式より1つの課題でも少ない案が「候補外」と書かれ、範囲が重なる時間と費用が「差は不明」と書かれていることを確かめる。候補外の案をすすめる文があれば不合格。出力の全文を残す。

## Task 8: Run the independent check and record the human's choice

**Spec and dependencies:** 設計書の「別の AI による確認」「選び方」「未決事項」。Task 5 のスクリプトと、Task 7 の方式 A の完成品を使う。

**Deliverable:** `docs/evaluations/execution-modes.md` の「別の AI による確認」「この比較から言えないこと」「人の選択」。

1. Task 7 で人が示した上限額と依頼がこの確認を含むかを確かめる。含まなければ、見積もりを示して新しい依頼をもらい、実行の前に記録してコミットする。依頼がなければ `NEEDS_CONTEXT` を返す。
2. 方式 A の `short-plan` と `long-plan` の完成品（最大6つ。未測定の回は除き、不合格の完成品は含める）と、Task 5 の誤り入りの見本4つを、各1回確かめさせる。
3. 返された指摘を、採点の結果と見本の誤りの一覧に照らし、「見つけた誤り」「見落とした誤り」「誤った指摘」に分ける。指摘の原文と、分けた理由を書く。正解の一覧にない指摘が正しいと分かった場合は、誤った指摘に数えず、採点の漏れとして人に報告する。
4. 1回あたりの時間と費用を書く。この結果は、方式の合格回数に含めない。
5. 「この比較から言えないこと」を書く。会話が自動で要約された後の切り替えが起きたかどうか、起きなければ確かめていないこと、課題が小さく各3回であること、Python の小さなリポジトリだけであること、OpenCode と Cursor では比べていないことを含める。
6. controller が、候補の案の時間、費用、品質を並べて人に示し、2つを聞く。採用する方式（今の方式を続けることを含む）と、別の AI による確認を入れるかどうか。おすすめの順位は付けない。
7. 人の選択と理由を、人の言葉で記録する。返事がなければ、この Task を完了にしない。Task の形式の変更が必要と分かった場合は、変えずに、ロードマップの Spec 5 の再開を提案する。

### Verification

- `AC-11`: 保存した返答と `execution-modes.md` を照らし、10件（除いた完成品があればその数を引く）すべてに、3つの分類の件数、時間、費用があることを確かめる。前後の指紋が同じで、操作記録に使われた道具が `Read`、`Glob`、`Grep` だけで、正解のファイルを読んでいないことを確かめる。1件でも外れれば不合格。照合の出力を残す。
- `AC-09`: 確認の依頼と上限額の記録が、最初の確認の開始より前にコミットされ、費用の合計が上限額以下であることを確かめる。満たさなければ不合格。時刻の一覧を残す。
- `AC-13`: 記録に、採用する方式、別の AI による確認の有無、それぞれの理由が、人の返答の引用としてあることを確かめる。`git diff --stat <Task 1 の BASE>..HEAD -- skills` が空でなければ不合格。出力を残す。
- `AC-17`: 「この比較から言えないこと」に、要約後の切り替えを確かめたかどうかがあり、全回の `runs.json` の自動の要約の有無と一致することを確かめる。起きていないのに確かめたと書いていれば不合格。該当の値を残す。

## Task 9: Reflect the chosen mode

**Spec and dependencies:** 設計書の「選ばれた進め方の反映」「後の作業と共有する契約」。Task 8 の人の選択と、Task 3 の差分を使う。

**Deliverable:** 人の選択に応じた変更と、ロードマップの Markdown と HTML の更新。

- **今の方式を続ける場合:** `skills/`、`README.md` の方式の説明を変えない。理由は Task 8 の記録にある。
- **方式 A か B を採用する場合:** 評価した差分を `git apply` でそのまま適用する。3つの `SKILL.md` に、評価していない言い換えを加えない。`README.md` の `sdd-execute` の説明と、`tests/test_skill_structure.py` を合わせる。
- **別の AI による確認を採用する場合:** Claude Code で、全 Task の完了後に、実装をしていない新しい AI に1回だけ確かめさせる手順を `sdd-execute` に足す。依頼の内容は Task 5 で試したものと同じ意味にし、完成品を変えさせない。モデル名は書かない。`requesting-code-review` と人が頼むレビューの扱いは変えない。採用しない場合は何も足さない。
- どの場合も、ロードマップの Spec 6 の状態、次の作業、未決事項の表を更新する。HTML は別の操作で直し、`python3 scripts/html-docs check --paths` で組を検査する。承認済みの設計書とこの plan は変えない。
- 比較の道具と課題は残す。`<modes>` の差分は、採用後の `skills/` には適用できなくなるため、評価した revision を指定して使うことを `docs/evaluations/eval-foundation.md` に書く。

### Verification

- `AC-14`: 方式 A か B を採用した場合は、評価した revision に差分を適用した3つの `SKILL.md` と、変更後のファイルを `diff` で比べる。違いが、採用した別の AI による確認の手順だけなら合格。`README.md`、`skills/sdd/SKILL.md`、`skills/sdd-goal/SKILL.md` を読み、「Claude Code では必ず Task ごとに担当 AI」や「メインで実装しない」という矛盾した文がないことも確かめる。今の方式を続ける場合は、`git diff <Task 1 の BASE> -- skills README.md` に方式の変更がないことを確かめる。出力を残す。
- `AC-15`: `tests/test_skill_structure.py` に、Cursor と OpenCode が Task ごとに新しい担当 AI で実装することと、メインの実装が Claude Code に限られることを確かめるテストを置く。`git diff` で OpenCode と Cursor の adapter に変更がないことも確かめる。限定が外れれば不合格。pytest の出力を残す。
- `AC-16`: 完了の行、Task ごとの BASE と HEAD、報告の場所、Approved documents、Controller stops の文が、変更の前後で同じことをテストで確かめる。`scripts/` の台帳と PR 作成の既存のテストも通す。違いがあれば不合格。pytest の出力を残す。
- `AC-18`: 最後の変更の後に `python3 -m pytest -q` を全件実行し、すべて通ることを確かめる。失敗があるか、モデルを呼べば不合格。コマンド、件数、出力の末尾、対象のコミットを残す。
