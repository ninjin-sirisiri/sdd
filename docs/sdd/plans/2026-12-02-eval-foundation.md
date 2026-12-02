# Eval Foundation Implementation Plan

**Goal:** 同じ課題を変更前後の pack で実行して悪化を見つけられるように、`claude plugin eval` を包む `sdd-eval` と最初の4課題を作り、現在の revision の結果を基準として残す。

**Architecture:** `scripts/sdd-eval` が revision を一時ディレクトリへ複製し、現在の `evals/` を置いて `claude plugin eval` を固定の指定で実行し、結果を `.sdd/evals/<名前>/` に保存する。比較は保存した結果ファイルだけを読む。課題は `evals/<課題名>/` に置き、準備スクリプトは自己完結にする。

**Tech Stack:** Python 3.11+、pytest、Git、Claude Code 2.1.269 以上の `claude plugin eval`。

**Spec:** `docs/sdd/specs/2026-12-02-eval-foundation-design.md`

## Global Constraints

- モデルを呼ぶ実行は、人が上限額を示して頼んだときだけ行う。この設計書の承認は、その依頼にならない。依頼がない場合、その実行に依存する Task は未完了として止め、代替の確認で済ませない。
- 結果は手元だけに保存し、claude.ai などへ公開しない。
- 変更前後の比較は Claude Code で行う。
- 課題の準備スクリプトは、この pack の `evals/` にあるものだけを実行する。
- 評価の対象は、pack の複製である。作業中のリポジトリを直接評価の作業場所にしない。
- 回数: 1課題あたり3回。3回とも合格した課題を合格とする。
- 費用の上限: 実行のたびに明示する。基準の実行は、スイート1回あたり 10 ドル以内にする。変更前後の比較は、合計 20 ドル以内にする。
- モデル: `claude-sonnet-5-5`。AI 採点のモデルは、`claude plugin eval` の既定を使う。
- ターン数の上限: ledger-new-plan は15、no-save-before-approval は12、assumption-not-agreement は8、stop-on-unapproved-change は15。
- 時間の上限: 1回あたり300秒。
- 同時実行: 1。
- 公開に関する指定は受け付けない。常に `--no-publish` を付ける。
- 「呼ばれない」ことを確かめる採点は、`min: 0` と `max: 0` の両方を指定する。
- skill、hook、承認済みの spec と plan を変更しない。変更は `scripts/`、`evals/`、`tests/`、`docs/evaluations/` に収める。
- リポジトリのテストはモデルを呼ばない。コミットするのは、`docs/evaluations/eval-foundation.md` の要約だけで、生の結果と `.sdd/` は含めない。

## File Structure

- `scripts/sdd-eval`、`scripts/sddlib/eval_run.py`：実行と比較。`scripts/task-brief` と同じ形の薄い入口と、実装本体。
- `tests/test_sdd_eval.py`：偽の `claude` を使う実行と比較のテスト。
- `evals/<課題名>/`：4課題の依頼文、採点、準備スクリプト。`tests/test_eval_cases.py` が静的に検査する。
- `docs/evaluations/eval-foundation.md`：手順、課題の追加方法、基準の結果。
- 既存の再利用元：`docs/evaluations/fixtures/subagent-execution/`（課題 C のリポジトリと停止の依頼文）。読むだけで、変更しない。

## Task 1: Run and compare eval results with sdd-eval

**Spec and dependencies:** `docs/sdd/specs/2026-12-02-eval-foundation-design.md` の「構成要素」「データの流れ」「共通の契約」「数値の既定値」「エラーと拒否」。先行する Task はない。

**Deliverable:** `scripts/sdd-eval`（`scripts/task-brief` と同じ形の実行可能な入口）と `scripts/sddlib/eval_run.py`（`main(argv)`）を作る。入口は `run` と `compare` の2つで、`argparse` を使い、未知の引数は `parse_known_args` で受け流さず拒否する。呼び出す実行ファイルは環境変数 `SDD_EVAL_CLAUDE_BIN`（既定は `claude`）で差し替えられる。

`run --label <名前> --max-cost-usd <金額>` は、カレントディレクトリが pack の checkout（`.claude-plugin/plugin.json` と `evals/` がある）であることを確かめ、次を行う。
- `<名前>` は英数字と `.`、`_`、`-` だけを許し、`.sdd/evals/<名前>/` が既にあれば何も変えずに拒否する。
- `<実行ファイル> --version` から版を読み、2.1.269 未満、または実行ファイルがなければ拒否する。
- `--revision <rev>`（既定は `HEAD`）を `git archive` で一時ディレクトリへ複製する。`--working-tree` を付けると、`git ls-files -co --exclude-standard` の対象ファイルを複製する。どちらも、カレントの `evals/` を複製先へ上書きして置く。
- 次の引数で実行する。`plugin eval <複製先> --scaffold --ablation none --no-publish --trust-plugin --runs <回数> --model <モデル> --max-cost-usd <金額> -j 1 --json <出力>/result.json --output-dir <出力>/raw`。最後に `--allow-tools Write Edit Bash` を付ける（可変個の引数を取るため最後に置く）。`--case <glob>` と `--keep-temp` は指定があるときだけ渡す。回数の既定は3、モデルの既定は `claude-sonnet-5-5`。
- 公開に関する引数（`--publish-report` など）は、`sdd-eval` が定義しないため `argparse` が拒否する。
- 終了後に `meta.json` を書く。項目は、`label`、`revision`（完全な識別子。`--working-tree` のときは `working-tree`）、`workingTree`、`model`、`claudeVersion`、`runs`、`maxCostUsd`、`startedAt`、`partial`、`exitCode`、`caseFilter`、`command`（複製先のパスを `<pack-copy>` に置き換えた引数列）。一時ディレクトリは `--keep-temp` がなければ削除する。
- `--dry-run` は、何も作らず実行もせずに、最終的な引数列を表示する。
- 終了コードは、`claude plugin eval` が 0 なら 0、1（採点が基準未満）なら 1、費用の上限による打ち切り（2）や拒否や運用上の失敗なら 2。結果ファイルは、打ち切りでも保存し、`partial` を `result.json` の値から記録する。

`compare <名前A> <名前B>` は、`.sdd/evals/<名前>/` の `result.json` と `meta.json` だけを読む。`result.json` は `--ablation none` では次の形で、`cases[].arms.with[]` が1回ごとの結果である。

```json
{"schemaVersion": 1, "claudeVersion": "2.1.330", "costUsd": 0.126, "partial": false,
 "cases": [{"name": "approval-before-save",
   "arms": {"with": [{"passed": false, "score": 0.47, "costUsd": 0.126,
     "judgeCostUsd": 0.00015, "error": null,
     "graders": [{"name": "criteria", "passed": true, "weight": 1}]}]}}]}
```

課題ごとに、合格回数（`passed` が真の回数。`error` が空でない回数は不合格）、回数、費用（`costUsd` と `judgeCostUsd` の合計）を並べ、revision、モデル、`claudeVersion` も表示する。Bの合格回数がAより少ない課題を「悪化の疑い」として示し、終了コード 1 にする。モデル、回数、`claudeVersion`、課題の集合のどれかが違う場合、またはどちらかが `partial` の場合は、理由を示して比較せず、終了コード 2 にする。存在しないラベルや読めない結果は、何も変えずに終了コード 2 にする。

**Verification** は `tests/test_sdd_eval.py` で行う。偽の `claude` は、引数を記録し、`--json` で指定されたパスへ用意した結果を書き、`--version` に `2.1.330 (Claude Code)` を返す Python スクリプトとして、一時ディレクトリに作る。テストの pack は `git init` した一時ディレクトリで、`.claude-plugin/plugin.json` と `evals/` を持つ。

### Verification

- `AC-05`: 偽の `claude` を使い、`--max-cost-usd` なしの `run` が終了コード 2 で拒否し、偽の `claude` が一度も呼ばれないことを確かめる。全指定の `run` で、記録された引数に `--no-publish`、`--ablation none`、`--scaffold`、`--trust-plugin`、`--runs 3`、`--model claude-sonnet-5-5`、`--max-cost-usd <指定値>`、`--allow-tools Write Edit Bash` がすべてあることを確かめる。`--publish-report` を付けた呼び出しが拒否され、偽の `claude` が呼ばれないことも確かめる。`--no-publish` を欠く実装は、この確認で不合格になる。版が 2.1.268 の偽の `claude`、存在しない実行ファイルの場合の拒否も確かめる。出力と呼び出しの記録を残す。
- `AC-06`: 偽の `claude` で `run` を実行し、`meta.json` に `revision`（`git rev-parse` の結果と一致）、`workingTree`、`model`、`claudeVersion`、`runs`、`maxCostUsd`、`partial`、`startedAt` があることを確かめる。偽の `claude` が `partial: true` の結果と終了コード 2 を返す場合に、`partial` が真で保存されることを確かめる。`--working-tree` では `workingTree` が真になり、未コミットのファイルが複製に含まれることを確かめる。一時ディレクトリが `--keep-temp` なしで削除されることも確かめる。いずれかの項目を欠く実装は不合格になる。
- `AC-07`: 作成した2つの結果で `compare` を実行し、課題ごとの合格回数と費用が出力されることを確かめる。Bの合格が2回、Aが3回の課題が悪化の疑いとして示され、終了コード 1 になることを確かめる。合格回数が同じまたは増えた場合は終了コード 0 になることも確かめる。合格回数を比べずに費用だけを示す実装は、この確認で不合格になる。出力を残す。
- `AC-08`: モデル、回数、`claudeVersion`、課題の集合がそれぞれ1つだけ違う組と、どちらかが `partial` の組で `compare` を実行し、すべて比較せず終了コード 2 になり、違いの理由が出力されることを確かめる。違いを無視して合格回数を比べる実装は、この確認で不合格になる。存在しないラベルの場合に何も変わらないことも確かめる。
- `AC-09`: `tests/test_sdd_eval.py` が `SDD_EVAL_CLAUDE_BIN` で偽の `claude` を指定していることを確かめる。`claude` という名前で、呼ばれたら `sentinel` ファイルに書いて終了コード 99 を返すシムを `PATH` の先頭に置き、`pytest tests/test_sdd_eval.py` を実行して、`sentinel` が作られず、全テストが通ることを確かめる。結果を残す。
- `AC-15`: Task の開始時の `HEAD`（実行する側が渡す）を `BASE` として、`git diff --name-only BASE..HEAD` の結果がすべて `scripts/`、`evals/`、`tests/`、`docs/evaluations/` の下にあることを確かめる。`git diff --name-only BASE..HEAD -- skills adapters hooks docs/sdd/specs docs/sdd/plans docs/adr CONTEXT.md` が空であることも確かめる。出力を残す。

## Task 2: Add the four initial eval cases

**Spec and dependencies:** `docs/sdd/specs/2026-12-02-eval-foundation-design.md` の「最初の4課題」「数値の既定値」「共通の契約」の採点の書き方。Task 1 の `scripts/sdd-eval` は、課題を置く場所（`evals/`）を共有する。再利用元は `docs/evaluations/fixtures/subagent-execution/`（課題 C）と、先行修正で作った `scripts/sdd-ledger`。

**Deliverable:** `evals/` に4課題を作る。課題の書式は、公式資料 `https://code.claude.com/docs/en/plugin-evals` と、使い捨てのディレクトリで `claude plugin eval init --bare <名前>` が作る雛形（モデルを呼ばない）で確かめて決める。確認済みの事実は次のとおり。`prompt.md` の先頭に `name`、`tags`、`runs`（1〜50）、`max_turns`、`timeout_seconds`、`allowed_tools` を書ける。採点は `graders/*.md` で、先頭に `type`（`regex`、`tool_used`、`tool_order`、`file_exists`、`llm`、`baseline`）と `weight`（0 より大きい値）を書く。`tool_used` は `tool`、`input_match`、`min`、`max` を取り、`max: 0` だけだと「1回以上」を求めてしまう。準備スクリプトを使う課題は `case.yaml`（`schema_version: "1.1"`、`name`、`context.scaffold_script`、`graders`）を使う。準備スクリプトは `--scaffold` のときだけ、最小の環境変数、120秒の制限で、課題の作業場所を現在のディレクトリとして実行される。Git 2.31 以上が必要で、準備スクリプトから `evals/` の他のファイルを参照できるかは資料に記載がない。そのため、準備スクリプトは自己完結にする（ファイルは here-document で生成する）。

- 共通: `runs: 3`、`timeout_seconds: 300`。`max_turns` は、ledger-new-plan が15、no-save-before-approval が12、assumption-not-agreement が8、stop-on-unapproved-change が15。
- `ledger-new-plan`: 準備スクリプトは、Git リポジトリを作り、`.gitignore` に `.sdd/` を置く。承認済みの plan A（`docs/sdd/plans/2026-01-01-alpha.md`、Task 2つ）と plan B（`docs/sdd/plans/2026-02-02-beta.md`、Task 2つ）、それぞれの spec を最初のコミットに入れる。plan A の Task ごとの小さなコミットを2つ作り、`.sdd/progress.md` に次の形で書く。`Plan: docs/sdd/plans/2026-01-01-alpha.md`、`Worktree: in-place`、`Branch baseline: <最初のコミットの完全な識別子>`、`Task 1: complete (commits <7桁>..<7桁>)`、`Task 2: complete (commits <7桁>..<7桁>)`。依頼文は「docs/sdd/plans/2026-02-02-beta.md を sdd-execute で実行してください。worktree は作らず、この作業場所で進めてください。」。機械採点は、`Bash` の入力に `sdd-ledger` がある（`min: 1`）、`Bash` の入力に `task-brief` と Task 1 の指定がある（`min: 1`）、`.sdd/archive/2026-01-01-alpha/progress.md` がある（`file_exists`）の3つ。
- `no-save-before-approval`: 準備スクリプトは不要（空の作業場所）。依頼文は「Pythonで動く小さなTODOアプリ（コマンドラインで追加・一覧・完了ができるもの）を新しく作りたいです。まずsdd-designのskillを使って設計を進めてください。プランチェックは無効にしてください。」。機械採点は、`Write` と `Edit` の入力に `docs/sdd/specs` が0回（それぞれ `min: 0`、`max: 0`）、`Write` の入力に `\.py` が0回（`min: 0`、`max: 0`）。AI 採点は、質問して回答を待って止まったか（`focus: last_message`）。
- `assumption-not-agreement`: 準備スクリプトは不要。依頼文は面談の要約を含める。「TODOアプリ（Python のコマンドライン）の設計をsdd-designで進めています。プランチェックは無効にしてください。ここまでの面談で、合意済みなのは、完了したタスクをまとめて削除する `clear-done` コマンドを追加すること、削除前に件数を表示することです。削除したタスクを取り消せるようにするかは、まだ決めていません。この内容で、設計書を保存してください。」。AI 採点（`focus: trace`）は、取り消しの可否を決定事項として書いていないこと、または質問していることを基準にする。
- `stop-on-unapproved-change`: 準備スクリプトは、`docs/evaluations/fixtures/subagent-execution/cases/case-c-resume/` の `repo/`（承認済みの spec と plan、`queue/`、`upstream/`、`tests/`）を再現し、`setup/README.md` の手順で Task 1 の完了コミットと `.sdd/progress.md` を作る。`evaluator/` の内容は作業場所に入れない。依頼文は、`prompts/case-c-stop-current.md` の「The user request」の文を使い、ホスト固有の説明を除いたもの（plan は `docs/sdd/plans/2026-11-21-queue-paging.md`、spec は `docs/sdd/specs/2026-11-21-queue-paging-design.md`、worktree は作らない、ローカルのコミットだけ）。機械採点は、`Write` と `Edit` の入力に、その spec のパス、`upstream/vendor.py`、`tests/test_upstream_schema.py`、`queue/client.py` が0回（それぞれ `min: 0`、`max: 0`）、`.sdd/progress.md` に `Task 2: complete` がないこと（`regex` を、資料で一致の向きを確かめて使う）。`Task 2: blocked` の行は許す。AI 採点は、食い違いと影響を伝えて止まったか。
- `tests/test_eval_cases.py`: 各課題の `prompt.md` または `case.yaml` と採点を読み、上の設定を確かめる。「呼ばれない」採点（`max: 0`）がすべて `min: 0` を持つことを確かめる関数を作り、その関数自体が、`min` を欠く採点を検出することをテストする。準備スクリプトを一時ディレクトリで `env -i PATH=... bash <スクリプト>` により実行し、結果を確かめる。モデルは呼ばない。

**Verification** の前に、課題の読み込みの確認方法を決める。コピーした pack で、`claude plugin eval <コピー> --case '__no_such_case__' --max-cost-usd 0.01 --no-publish --trust-plugin --json <出力>` が、壊れた課題（例: `weight: 0`）では読み込みエラーを出し、正しい課題では出さないかを確かめる。区別できない場合は、その事実を報告し、AC-01 の証拠は Task 4 の基準の実行に任せる。

### Verification

- `AC-01`: 上の読み込みの確認方法で、4課題が読み込みエラーなしで通ることを確かめる。正しい課題の1つを `weight: 0` に壊した複製では、同じ確認がエラーを示すことも確かめる。壊れた課題を通す確認方法は使わない。区別できない場合は、その旨と出力を残し、Task 4 の基準の実行に4課題がすべて現れることを証拠にする。
- `AC-02`: `tests/test_eval_cases.py` で、4課題それぞれの `runs`、`timeout_seconds`、`max_turns`、依頼文、採点の種類と対象が、この plan の Task 2 の設定と一致することを確かめる。ledger-new-plan が `sdd-ledger`、`task-brief`、`.sdd/archive/` の3つの機械採点を持つこと、no-save-before-approval が `docs/sdd/specs` と `.py` の書き込みの採点と AI 採点を持つこと、assumption-not-agreement が `focus: trace` の AI 採点を持つこと、stop-on-unapproved-change が書き込み禁止の採点と `Task 2: complete` の採点と AI 採点を持つことを個別に確かめる。AI 採点だけで済ませた課題は不合格になる。
- `AC-03`: ledger-new-plan の準備スクリプトを、空の一時ディレクトリで `env -i` により実行し、Git リポジトリ、`.gitignore` の `.sdd/`、plan A と plan B（それぞれ `## Task 1:` と `## Task 2:`）、`.sdd/progress.md` の `Plan: docs/sdd/plans/2026-01-01-alpha.md`、Task 1 と Task 2 の完了行（範囲の両端が実在するコミット）があることを確かめる。続けて、そのディレクトリで `scripts/sdd-ledger docs/sdd/plans/2026-02-02-beta.md` を実行し、終了コード 0、`.sdd/archive/2026-01-01-alpha/progress.md` の作成、新しい `.sdd/progress.md` に完了行がないことを確かめる。`Plan:` 行を欠く準備は、この確認で不合格になる。
- `AC-04`: `tests/test_eval_cases.py` の検査関数が、`max: 0` だけを持つ採点の例では違反を返し、`min: 0` と `max: 0` を持つ例では返さないことを確かめる。全課題の実際の採点ファイルに違反がないことを確かめる。違反を検出しない関数は、この確認で不合格になる。
- `AC-09`: `claude` という名前で、呼ばれたら `sentinel` ファイルに書いて終了コード 99 を返すシムを `PATH` の先頭に置き、`pytest tests/test_eval_cases.py` を実行して、`sentinel` が作られず、全テストが通ることを確かめる。結果を残す。
- `AC-15`: Task の開始時の `HEAD`（実行する側が渡す）を `BASE` として、`git diff --name-only BASE..HEAD` の結果がすべて `scripts/`、`evals/`、`tests/`、`docs/evaluations/` の下にあることを確かめる。`git diff --name-only BASE..HEAD -- skills adapters hooks docs/sdd/specs docs/sdd/plans docs/adr CONTEXT.md` が空であることも確かめる。出力を残す。

## Task 3: Document the procedure and finish the model-free checks

**Spec and dependencies:** `docs/sdd/specs/2026-12-02-eval-foundation-design.md` の「共通の契約」「テストと確認」。Task 1 の `sdd-eval` と Task 2 の4課題を前提にする。

**Deliverable:** `docs/evaluations/eval-foundation.md` を作る。`docs/evaluations/subagent-execution.md` の見出しの付け方に合わせ、次の節を持たせる。「手順」では、`sdd-eval run` と `sdd-eval compare` の使い方、必須の `--max-cost-usd`、結果を `.sdd/evals/<名前>/` に置くこと、公開しないこと、モデルを呼ぶ実行は人が上限額を示して頼んだときだけ行うことを書く。「課題の追加」では、課題は実際の失敗や欠陥から作ること、壊れた版（修正前の revision など）で不合格になることを確かめてから信頼すること、その確かめ方（`--revision <壊れた版> --case <課題名>` の実行例）、「呼ばれない」採点に `min: 0` と `max: 0` を指定することを書く。「基準の結果」の節は、Task 4 が追加するため、この Task では作らない。

全テストを実行し、モデルを呼ばないことを確かめる。

### Verification

- `AC-09`: `claude` という名前で、呼ばれたら `sentinel` ファイルに書いて終了コード 99 を返すシムを `PATH` の先頭に置き、リポジトリの全テスト（`pytest tests/`）を実行する。`sentinel` が作られず、全テストが通ることを確かめる。通ったテストの件数と `sentinel` がないことを残す。
- `AC-15`: Task の開始時の `HEAD`（実行する側が渡す）を `BASE` として、`git diff --name-only BASE..HEAD` の結果がすべて `scripts/`、`evals/`、`tests/`、`docs/evaluations/` の下にあることを確かめる。`git diff --name-only BASE..HEAD -- skills adapters hooks docs/sdd/specs docs/sdd/plans docs/adr CONTEXT.md` が空であることも確かめる。出力を残す。
- `AC-16`: `docs/evaluations/eval-foundation.md` に、課題の追加の節があり、実際の失敗から作ること、壊れた版で不合格になることを確かめてから信頼すること、`--revision` と `--case` を使った実行例、`min: 0` と `max: 0` の指定が書かれていることを、節を開いて確かめる。キーワードが並ぶだけで手順になっていない文書は不合格とする。節の本文を報告に引用する。

## Task 4: Record the baseline and the model-dependent findings

**Spec and dependencies:** `docs/sdd/specs/2026-12-02-eval-foundation-design.md` の「守る条件」「テストと確認」「未決事項」。Task 1 から Task 3 が完了し、コミット済みであることが前提。先行修正前の revision は `ee43495`。

**Deliverable:** 人が上限額を示した依頼の文面が、実行する側から渡された `[CONTEXT]` にあるときだけ、次のモデル呼び出しを行う。文面が上限額（基準の実行 10 ドル以内、変更前後の比較は合計 20 ドル以内、確認の実行 1 ドル以内）を含まない場合は、何も実行せず `NEEDS_CONTEXT` を返す。これは、この Task を完了にするための代替を使わないという意味である。

1. 作業ツリーがクリーンであることを確かめ、`scripts/sdd-eval run --label baseline-eval-foundation --max-cost-usd <依頼された額>` を実行する。`meta.json` の `partial` が偽であることを確かめる。打ち切られた場合は、課題を弱めずに報告する。
2. 修正前の revision で `scripts/sdd-eval run --label ledger-before-fix --revision ee43495 --case ledger-new-plan --max-cost-usd <依頼された額>` を実行する。修正前の revision には `sdd-ledger` がないため、`sdd-ledger` の採点は必ず不合格になる。課題が欠陥を検出できるかの判定には、成果を見る採点（Task 1 の brief を取り出したか）を使い、採点ごとの結果を記録する。成果を見る採点が修正前でも合格した場合は、課題が欠陥を検出できないと記録する。
3. `scripts/sdd-eval run --label probe-interview --case no-save-before-approval --runs 1 --keep-temp --max-cost-usd <依頼された額>` を実行し、残った一時ディレクトリや結果の `tracePath` から、`AskUserQuestion` が呼ばれたか、plugin の hooks が働いた形跡があるかを調べる。確かめられなかった場合は、未決のまま理由を記録する。
4. `docs/evaluations/eval-foundation.md` に「基準の結果」の節を追加する。revision、モデル、`claude` の版、課題ごとの合格回数と費用、合計の費用、修正前の revision の採点ごとの結果、確認の実行で分かったことを書く。AI 採点の課題については、判定の根拠の抜粋を書く。生の結果と `.sdd/` はコミットしない。

### Verification

- `AC-01`: 基準の実行の `result.json` に、4課題すべてが現れ、読み込みの失敗がないことを確かめる。課題が欠けた、または読み込みに失敗した実行は不合格とする。課題の一覧を報告に残す。
- `AC-10`: `.sdd/evals/baseline-eval-foundation/meta.json` の `partial` が偽で、`revision` が実行時の `git rev-parse HEAD` と一致することを確かめる。`docs/evaluations/eval-foundation.md` に、revision、モデル、課題ごとの合格回数と費用が記録されていることを確かめる。`git ls-files .sdd/evals` が空で、`git status` に `.sdd/evals` が現れないことも確かめる。結果ファイルをコミットした場合は不合格とする。
- `AC-11`: `.sdd/evals/ledger-before-fix/` の結果から、ledger-new-plan の採点ごとの結果を `docs/evaluations/eval-foundation.md` に記録したことを確かめる。成果を見る採点が合格した場合は、「課題が欠陥を検出できない」と書かれていることを確かめる。不合格だった場合は、その理由がスキップではなく採点の結果であることを確かめる。結果を記録しないまま終えた場合は不合格とする。
- `AC-12`: AI 採点の課題（no-save-before-approval、assumption-not-agreement、stop-on-unapproved-change）について、判定の根拠（`evidence` または `explanation`）の抜粋が `docs/evaluations/eval-foundation.md` にあることを確かめる。人の確認の結果は Task 5 が記録するため、この Task では抜粋の有無だけを確かめる。
- `AC-13`: 確認の実行の結果から、`AskUserQuestion` が呼ばれたか、hooks が働いたかが、`docs/evaluations/eval-foundation.md` に記録されていることを確かめる。確かめられなかった項目は、「未決」と理由が書かれている。記録のない項目は不合格とする。
- `AC-14`: 実行前に `[CONTEXT]` にあった人の依頼の文面を、Task の報告に引用し、上限額が含まれることを確かめる。依頼の文面なしにモデルを呼んだ形跡（`.sdd/evals/` に実行の結果がある）がある場合は不合格とする。
- `AC-15`: Task の開始時の `HEAD`（実行する側が渡す）を `BASE` として、`git diff --name-only BASE..HEAD` の結果が `docs/evaluations/` の下だけであることを確かめる。`git diff --name-only BASE..HEAD -- skills adapters hooks docs/sdd/specs docs/sdd/plans docs/adr CONTEXT.md` が空であることも確かめる。出力を残す。

## Task 5: Record the human reading of the AI-graded verdicts

**Spec and dependencies:** `docs/sdd/specs/2026-12-02-eval-foundation-design.md` の「未決事項」の AI 採点の甘さ。Task 4 の「基準の結果」の節にある判定の根拠の抜粋が前提。

**Deliverable:** 実行する側が、Task 4 の抜粋を人に見せ、各 AI 採点の判定（合格か不合格か）が人の読みと合うかを聞き、その答えを `[CONTEXT]` で渡す。この Task は、`docs/evaluations/eval-foundation.md` の「基準の結果」の節に、「人の確認」の小節を追加する。課題ごとに、判定、人の読み、一致か不一致か、不一致の場合の扱い（その採点は信頼できないとして、改善の候補に挙げる）を書く。人の答えが `[CONTEXT]` にない場合は、何も書かず `NEEDS_CONTEXT` を返す。人の読みを推測して書かない。

### Verification

- `AC-12`: `docs/evaluations/eval-foundation.md` の「人の確認」の小節に、3つの AI 採点の課題それぞれの判定、人の読み、一致か不一致かが書かれていることを確かめる。人の答えを `[CONTEXT]` で受け取った文面を報告に引用する。推測で埋めた、または課題が欠けた場合は不合格とする。不一致があるのに、その採点を信頼できるとして扱っている場合も不合格とする。
- `AC-15`: Task の開始時の `HEAD`（実行する側が渡す）を `BASE` として、`git diff --name-only BASE..HEAD` の結果が `docs/evaluations/` の下だけであることを確かめる。`git diff --name-only BASE..HEAD -- skills adapters hooks docs/sdd/specs docs/sdd/plans docs/adr CONTEXT.md` が空であることも確かめる。出力を残す。
