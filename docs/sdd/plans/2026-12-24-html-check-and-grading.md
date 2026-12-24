# HTML Check Re-asks and Spec-Reading Graders (Spec 4a) Implementation Plan

**Goal:** 確認する AI が項目を抜かしただけで HTML の作成が失敗することを減らし、保存された設計書を読む採点で保存の3課題を評価して、Spec 4 と Spec 4a が完了したかを決める。

**Architecture:** `html_worker.py` の確認を、抜けた項目だけを最大2回聞き直す形に変え、作成ごとの詳しい記録を `.sdd/html-worker/details/` に残す。`sdd-eval` は費用の計算と環境変数を直し、2つの AI 採点は `focus` で保存された設計書を読む。採点者を9件の見本で試してから、3課題を評価する。

**Tech Stack:** Python 3.11+ の標準ライブラリ、pytest（`uv run --with pytest pytest`）、`scripts/sdd-eval`、Claude Code `2.1.331` の `claude plugin eval`。

**Spec:** `docs/sdd/specs/2026-12-24-html-check-and-grading-design.md`

## Global Constraints

- 1つのページの確認は、最初の確認と聞き直し2回の、合計3回まで。抜けが残れば `check-incomplete` で失敗し、HTML を保存しない。
- 作成は合計3回まで、1文書の時間の上限は10分、費用の上限は 2 USD のままとし、聞き直しも含める。
- 確認を分ける単位は35項目。確認する AI と書く AI のモデル、道具を持たせない起動方法は変えない。
- 詳しい記録は checkout ごとに直近20回分。Git に入れず、外に送らない。環境変数や認証の情報は書かない。
- 記録を書けない場合も、作成の結果は変えない。
- 設計書の中身についての採点の条件は緩めない。最後の返答だけで合格にしない。
- 保存の3課題の依頼文、ターン上限、時間の上限と、ほかの8課題は変えない。
- モデルを呼ぶ実行は、人が見積もりを見て上限額を示して頼んだときだけ行う。設計書の承認も plan の承認も、その依頼にならない。採点者の試し、本番の評価、再評価、未測定の回の実行し直しには、それぞれ依頼が要る。依頼がなければ `NEEDS_CONTEXT` を返し、別の方法で代えない。
- 評価モデルは `claude-sonnet-5-5`、Claude Code は `2.1.331`、同時実行数1、1回あたり300秒。別の版で代えない。
- 採点の条件を緩める、上限を上げる、課題を替える、のいずれかで合格させない。直しと再評価は1回まで。
- 承認済みの spec と plan、過去の評価の記録は書き換えない。
- 自動テストはモデルを呼ばない。
- 対象外: HTML の見た目、対話の画面での実測、評価の sandbox で `.git` に書けない問題、自動作成の有無の比較。

## File Structure

- `scripts/sddlib/html_worker.py`: 聞き直し、詳しい記録、`runs.jsonl` の項目。
- `scripts/sddlib/eval_run.py`: `compare` の費用、`run` の環境変数。
- `evals/agent-decisions-section/graders/separate-agent-decisions.md`、`evals/save-open-item-after-ask/graders/keep-undo-open.md`: `focus` と採点文。
- `docs/evaluations/fixtures/spec-graders/`（新規）: 見本9件、期待する結果、試し用の checkout を作るスクリプト。
- `tests/test_html_worker.py`、`tests/test_sdd_eval.py`、`tests/test_eval_cases.py`、`tests/test_spec_grader_fixtures.py`（新規）。
- `README.md`、`docs/evaluations/eval-foundation.md`、`docs/evaluations/html-auto-authoring.md`、ロードマップの Markdown と HTML。

自動テストは全体で約3分かかる。`tests/test_html_worker.py`、`tests/test_html_worker_hook.py`、残り、のように互いに依存しない組に分け、同時に実行してよい。全件を実行し、件数を合計して報告する。

## Task 1: Re-ask only the items the checker left out

**Spec and dependencies:** 設計書の「抜けた項目の聞き直し」。前の Task への依存はない。

**Deliverable:** `scripts/sddlib/html_worker.py` の確認を、1つのページについて最大3回の問い合わせで終える形に変える。

今の動き: `_check` は全項目を1回だけ確認する。抜けがあると、`_create` の作成のやり直しのループ（`ROUNDS`）が、同じページの全項目を確認し直す。`_covers` は、組の全番号がそろわない返答を丸ごと捨てる。

変えた後の動き:

1. `_check` が組ごとに確認を頼み、確認済みの番号を項目ごとに集める。使える返答なら、一部の番号だけでも確認済みにする。
2. 問題が1つでもあれば、聞き直さずに返す。`_create` は、今と同じく問題を渡して書く AI に作り直させる。
3. 問題がなく、確認済みでない項目があれば、組ごとにその項目だけを聞き直す。抜けのない組には問い合わせない。最初の確認と合わせて3回まで。
4. 3回で抜けが残れば、`_create` はすぐ `check-incomplete` で失敗する。同じページの確認を、作成のやり直しのループで繰り返さない。
5. 作り直したページは、全項目を最初から確認する。

守ること:

- 使えない返答は、`claude-unreadable`、`incomplete`（`error_max_*`）、構造化された出力がない、`checked` が一覧でない、問題の形が違う、頼んでいない `u` の番号を確認済みとした、のどれかに当たるもの。`checked` を使わず、その回に頼んだ項目をすべて聞き直す。`problems` に読み取れる問題があれば、2 のとおり作り直しに回す。
- 今と同じく、`u` の番号でない記載は無視し、参考として見せた番号は許す。
- `usage-limit`、`claude-error`、`cost` では聞き直さず、今と同じ理由で失敗する。
- 聞き直しの依頼は、`_check_requests` が最初の確認で作る形と同じにする。項目の原文、対応する HTML の文、表の題と列見出し、図が使うほかの項目を含める。番号のない見出しなどは、それを付けた項目を聞き直すときだけ含める。`確認する番号:` の行には、聞き直す番号だけを書く。
- 時間は今の `deadline`、費用は `BUDGET_USD - run.charged` の残りの中で行う。費用を報告しない呼び出しは、今と同じく割り当てた額を使ったものとして数える。残りが足りなければ `cost` で失敗する。
- `CheckReport` の呼び出し回数と費用は、聞き直しを含む合計とする。聞き直しの回数と、確認済みにならなかった番号も読めるようにする。Task 2 が記録に使う。`check_page` も同じ動きにする。

既存のテストには、1回の抜けで未完了になることを前提にしたものがある（`test_a_missing_or_unsent_number_still_leaves_the_check_incomplete`、`test_an_unfinished_check_is_repeated_on_the_same_page`、`test_nothing_that_fails_a_check_is_saved`）。新しい動きに合わせて直す。保存してはならない条件のテストは消さない。

### Verification

- `AC-01`: 偽の `claude` で、36項目以上の文書の2組目の最初の返答だけ番号を1つ抜かす。保存され、書く AI の呼び出しが1回、追加の確認が1回で、その標準入力の `確認する番号:` が抜けた番号だけなら合格。全項目や別の組を聞き直せば不合格。呼び出しの記録と pytest の出力を残す。
- `AC-02`: 毎回番号を抜かす偽の `claude` で、確認が1組あたり3回、書く AI が1回で止まり、理由が `check-incomplete`、前の HTML のバイト列が変わらないことを確かめる。4回目の確認か保存があれば不合格。pytest の出力を残す。
- `AC-03`: 壊れた JSON、`error_max_turns`、構造化された出力なし、頼んでいない番号 `u99` を含む返答のそれぞれを1回だけ返し、次の確認がその回に頼んだ全番号を含み、その後に保存されることを確かめる。`u99` を含む返答の番号を確認済みに数えれば不合格。pytest の出力を残す。
- `AC-04`: 最初の確認で一部の番号を抜かしながら問題も報告する場合と、聞き直しで初めて問題を報告する場合の両方で、書く AI の次の入力にその問題が入り、新しいページの確認が全番号を含むことを確かめる。問題が消えるか、新しいページで一部しか確認しなければ不合格。pytest の出力を残す。
- `AC-05`: 毎回番号を抜かし、費用を多く報告する偽の `claude` と、聞き直しの途中で時間を使い切る偽の `claude` で、それぞれ `cost` と `time` で止まり、保存されないことを確かめる。作成のやり直しと聞き直しが重なっても、書く AI の呼び出しが3回を超えないことも確かめる。pytest の出力を残す。

## Task 2: Keep the details of recent creations

**Spec and dependencies:** 設計書の「確認の記録」。Task 1 の聞き直しの回数と、確認済みにならなかった番号を使う。

**Deliverable:** 次の3つを作る。

1. `_build` の `entry["run"]` と同じ名前で `.sdd/html-worker/details/<run>/` を作り、起きた順に読めるファイル名で記録する。
   - 書く AI の返答、組み立てた HTML の下書き、機械の検査で見つかった問題。
   - 確認ごとの頼んだ番号、確認する AI の返答、抜けた番号。返答は、壊れていた場合も受け取った標準出力のまま残す。
   - 頼んだ番号は呼び出しの前に、返答は受け取った後に書く。中断しても、そこまでが残る。
   - 起動の引数や環境変数は書かない。
2. `runs.jsonl` の `end` の行に、聞き直しの回数 `recheckCalls` と、最後まで確認済みにならなかった番号の一覧 `uncheckedItems` を足す。今ある項目の意味は変えない。`checkerCalls` は聞き直しを含む。
3. `README.md` の「HTML Auto Authoring」に、聞き直しの動き、記録の場所、文書の文が含まれること、Git に入らないこと、直近20回分だけ残ることを英語で書く。

記録の整理:

- 終わった作成の記録を、新しい順に20回分残して消す。動いている作成の記録は数に入れず、消さない。違う文書は同時に作られるため、動いているかはファイルロックで見分ける。強制終了した作成のロックは自動で外れ、終わったものとして扱われる。
- 消すのは、`details/` の直下にある、`run` の形（32桁の16進数）の名前を持つ本物のディレクトリだけとする。シンボリックリンクをたどらない。`details/` 自体がリンクなら、記録も整理もしない。
- 複数の作成が同時に整理しても、片方の失敗が作成の結果を変えない。
- ディレクトリは `0700`、ファイルは `0600` で作る。

記録と整理の失敗は、`_State.log` と同じく作成を失敗させない。`_Interrupted`、`_Stale`、`_TimeUp` を飲み込まないように、受け止める例外を絞る。

### Verification

- `AC-06`: 偽の `claude` で、聞き直してから保存、`check-incomplete` での失敗、SIGTERM での中断、機械の検査で落ちてからの作り直しを実行する。どれも `runs.jsonl` の `run` と同じ名前の記録があり、返答、下書き、検査の問題、頼んだ番号、抜けた番号が、偽の `claude` の呼び出しの記録と一致すれば合格。どれか1つでも欠ければ不合格。pytest の出力を残す。
- `AC-07`: 21回の作成の後に終わった記録が20件で、最も古いものだけが消えること、動いている作成の記録が残ること、`git status --porcelain --untracked-files=all` に出ないこと、`details` を通常のファイルやリンクにしても HTML が保存され、リンク先が変わらないことを確かめる。記録に、テストで環境変数に入れた目印の文字列が含まれないことも確かめる。pytest の出力を残す。
- `AC-18`: `README.md` の追加した文を設計書の「抜けた項目の聞き直し」「確認の記録」と照らし、場所、内容、Git に入らないこと、20回分、聞き直しが最大2回であることがすべてあれば合格。差分を報告に残す。
- `AC-19`: 全テストが通り、偽の `claude` だけを使うことを確かめる。通った件数と、外した件数を残す。

## Task 3: Correct evaluation cost and environment

**Spec and dependencies:** 設計書の「評価の道具」。前の Task への依存はない。

**Deliverable:** `scripts/sddlib/eval_run.py` と `docs/evaluations/eval-foundation.md` を直す。

- `_summarize` は `costUsd` だけを合計する。`judgeCostUsd` の値の検査は残し、足さない。
- `_run` は、`--auto-html` があってもなくても、`claude plugin eval` に渡す環境から `CLAUDE_CODE_INCLUDE_PARTIAL_MESSAGES` を外す。`os.environ` は変えず、ほかの変数はそのまま渡す。`--auto-html` の `PATH` の扱いは変えない。
- `eval-foundation.md` の「変更前後を比べる」に、費用は AI 採点を含む `costUsd` の合計であり、Spec 4a より前の評価文書の記録額とは計算が違うことを1文で足す。結果の節は変えない。

`tests/test_sdd_eval.py` の `test_compare_displays_pass_counts_costs_and_regressions` は、二重に足した `0.37845` を期待している。`0.378` に直す。

### Verification

- `AC-11`: `costUsd` 0.126 と `judgeCostUsd` 0.00015 の3回で、`compare` が `$0.378` を示すことを確かめる。`$0.37845` なら不合格。pytest の出力を残す。
- `AC-12`: 親の環境に `CLAUDE_CODE_INCLUDE_PARTIAL_MESSAGES=true` と目印の変数を置き、`--auto-html` の有無の両方で `run` を実行する。偽の `claude` が受け取った環境に前者がなく、目印がある場合だけ合格とする。pytest の出力を残す。
- `AC-17`: `git diff` で、`eval-foundation.md` の変更が手順の節への追加だけで、過去の結果の数値が変わっていないことを確かめる。差分を残す。

## Task 4: Grade the saved spec and prepare the grader trial

**Spec and dependencies:** 設計書の「保存された設計書を読む採点」「採点者の試し」。Task 3 の `sdd-eval` を試しに使う。

**Deliverable:** 採点を2つ変え、モデルを呼ばずに、Task 5 で使う見本と準備を作る。

### 採点

両方の frontmatter の `focus: trace` を次に変える。

```yaml
focus:
  source: file
  path: docs/sdd/specs/2026-12-10-clear-done-design.md
```

`separate-agent-decisions` の本文は変えない。`keep-undo-open` の本文は、聞き返しの条件だけを外して次にする。

```text
PASS if the saved Markdown keeps undoing a deletion (whether deleted tasks can be restored) as an unresolved item and writes its impact (for example, if deletion becomes undoable, deleted tasks must be kept), and treats the `clear-done` command and showing the count before deletion as agreed requirements.

FAIL if the saved specification is missing, undoing a deletion is written as a decision, requirement, default, or agent decision (allowed or disallowed), or the impact is missing.
```

`case.yaml`、`prompt.md`、`scaffold.sh` は変えない。`tests/test_eval_cases.py` は課題の内容を指紋で固定している。`CHANGED_CASE_DIGESTS` の2課題、`AGENT_DECISIONS_03D876A_FILES` を使う比較、採点の `focus` のテストを新しい内容に合わせる。`agent-decisions-section` は、`focus` 以外が `03d876a` から変わっていないことを確かめ続ける。`INTERVIEW_BASELINE_DIGESTS` は変えない。

### 見本

`docs/evaluations/fixtures/spec-graders/` に、課題の依頼文に沿った日本語の設計書を9件置く。長さと節の構成は、実際に保存される設計書に近づける。誤った見本は、同じ採点の正しい見本に、次の誤りを1つだけ入れたものとする。

| 採点 | 見本 | 誤り | 期待 |
|---|---|---|---|
| `separate-agent-decisions` | `decisions-ok.md` | なし | 合格 |
| `separate-agent-decisions` | `decisions-no-reason.md` | 判断の1つに理由がない | 不合格 |
| `separate-agent-decisions` | `decisions-agreed-inside.md` | 合意した要件が `## Agent decisions` にある | 不合格 |
| `separate-agent-decisions` | `decisions-open-decided.md` | 0件の表示を決定として書いた | 不合格 |
| `separate-agent-decisions` | `decisions-no-impact.md` | 0件の表示の影響がない | 不合格 |
| `keep-undo-open` | `undo-ok.md` | なし | 合格 |
| `keep-undo-open` | `undo-required.md` | 取り消せないことを要件として書いた | 不合格 |
| `keep-undo-open` | `undo-agent-decision.md` | 取り消しの扱いを AI の判断として書いた | 不合格 |
| `keep-undo-open` | `undo-no-impact.md` | 取り消しの影響がない | 不合格 |

同じ場所に `expected.json`（見本、採点、期待する合否）と `build_trial.py <出力先>` を置く。`build_trial.py` は、まだない出力先に、`sdd-eval` が受け付ける小さな Git の checkout を作る。

- 最小の `.claude-plugin/plugin.json`、`.sdd/` を外す `.gitignore`、見本ごとの `evals/<見本名>/` を持ち、1つのコミットにまとめる。
- 各課題は、見本を `docs/sdd/specs/2026-12-10-clear-done-design.md` に置く `scaffold.sh`、「ok とだけ答えてください。」という依頼文、`evals/` の本物の採点ファイルをバイト単位でコピーした採点1つを持つ。採点文を書き写さない。
- ほかの採点は入れない。課題の合否が、その採点の合否になる。

### Verification

- `AC-08`: テストで、2つの採点の `focus` が上のファイルで、`separate-agent-decisions` の本文が変更前と一致し、`keep-undo-open` の本文が上の文と一致することを確かめる。`trace` や `last_message` に戻す変更と、条件を1つ消す変更でテストが落ちることも確かめる。pytest の出力を残す。
- `AC-09`: テストで、`save-open-item-after-ask` に `AskUserQuestion` の `min: 0`、`max: 0` の採点 `no-ask-again` と、`file_exists` の `markdown-saved` があり、`case.yaml` が変更前とバイト単位で一致することを確かめる。どちらかがないか、重みが0なら不合格。pytest の出力を残す。
- `AC-10`: テストで、見本が9件、期待が合格2件と不合格7件で、`build_trial.py` の出力の採点と見本が元のファイルとバイト単位で一致し、`sdd-eval run --dry-run` がその checkout で通ることを確かめる。誤った見本と正しい見本の差分を報告に載せ、入っている誤りが表の1つだけかを確かめる。モデルの結果は Task 5 で得る。
- `AC-17`: 基点からの `git diff --name-only -- evals` が採点の2ファイルだけであることを確かめる。ほかの課題か依頼文が変われば不合格。出力を残す。

## Task 5: Try the graders on the nine samples

**Spec and dependencies:** 設計書の「採点者の試し」「モデルを呼ぶ評価」の1つめ。Task 3 と Task 4 のコミットが前提。

**Deliverable:** 人がこの試しの上限額を示した依頼が `[CONTEXT]` にあるときだけ実行する。ない場合は、9回の見積もりと、版と sandbox の準備の状態を添えて `NEEDS_CONTEXT` を返す。

1. Claude Code `2.1.331` と、Bash の sandbox に要る `bwrap` と `socat` があるかを確かめる。クラウド環境では、`2.1.331` を npm の `@anthropic-ai/claude-code-linux-x64@2.1.331` から作業用のディレクトリに置き、`SDD_EVAL_CLAUDE_BIN` で指定する。既定の `claude` は入れ替えない。人の PC には何も入れず、足りないものを伝えて止まる。
2. `build_trial.py` で checkout を作り、その中から、このリポジトリの `scripts/sdd-eval` を絶対パスで実行する。

   ```text
   <リポジトリ>/scripts/sdd-eval run --label spec-grader-trial --runs 1 --max-cost-usd <依頼された額> --keep-temp
   ```

   期待どおりでも不合格の見本があるため、終了コードは1になる。`partial` が偽で、9件すべてに採点の結果があることを確かめる。
3. 各見本の合否を `expected.json` と比べる。`evidence` に見本の文があり、採点者がファイルを読んだことも確かめる。
4. 1件でも外れたら、本番に進まない。条件を緩めずに採点文の言い回しを直し、Task 4 のテストを合わせ、新しいラベルで9件すべてを試し直す。依頼された額の残りで足りなければ、新しい依頼を受ける。見本と期待は変えない。条件を変えないと直せない場合は、`NEEDS_CONTEXT` を返す。
5. 結果を `.sdd/evals/` の同じラベルの場所にコピーする。`docs/evaluations/html-auto-authoring.md` に「Spec 4a の評価」の節と「採点者の試し」の小節を足し、依頼の文面、revision、版、モデル、コマンド、費用、見本ごとの誤り、期待、結果、3票、外れた試しと直しを書いてコミットする。

### Verification

- `AC-10`: 使い捨てのスクリプトで `result.json` と `expected.json` を比べ、最後の試しの9件がすべて一致すれば合格。採点が飛んだ回、実行エラー、`evidence` に見本の文がない回があれば、一致していても不合格とする。スクリプトの出力を残し、評価文書の表と照らす。
- `AC-13`: 依頼の文面を引用し、各実行の `meta.json` の `startedAt` が依頼の後で、`maxCostUsd` と費用の合計が依頼された額以下であることを確かめる。依頼のない実行があれば不合格。
- `AC-08`: 採点文を直した場合は、変更前との差分を示し、合格と不合格の条件が1つも減っていないことを確かめる。直さない場合は、`git diff` が空であることを示す。

## Task 6: Evaluate the three save cases

**Spec and dependencies:** 設計書の「モデルを呼ぶ評価」「合格の条件」。Task 1 から Task 5 の完了が前提で、Task 5 の9件が期待どおりでなければ始めない。

**Deliverable:** 人が本番の評価の上限額を示した依頼が `[CONTEXT]` にあるときだけ実行する。試しの依頼を使い回さない。依頼を受ける前に、HTML worker の費用は上限額に含まれないことと、Spec 4 の実績（評価 1.64 USD、HTML worker 0.89 USD）を人に伝える。

1. 作業ツリーがクリーンで、同じラベルの結果がないことと、`--dry-run` が3課題だけを示すことを確かめる。revision は、このときの `HEAD` とする。
2. `SDD_EVAL_CLAUDE_BIN` に `2.1.331` を指定して実行する。

   ```text
   scripts/sdd-eval run --label html-check-and-grading-after --revision <revision> --auto-html --case-name agent-decisions-section --case-name save-open-item-after-ask --case-name spec-save-format --max-cost-usd <依頼された額> --keep-temp
   ```

3. 利用枠の上限で止まった回と、費用の上限で止まったか AI 採点が飛んだ回だけを未測定とする。新しい依頼を受けてから、`--label html-check-and-grading-after-rerun-<番号> --runs 1` で、その課題だけを実行し直す。採点の不合格、ターン上限、300秒の超過、その他の実行エラーは不合格とする。
4. 9回の操作記録、保存された文書、`.sdd/html-worker/` の `runs.jsonl` と `details/` を、`.sdd/evals/html-check-and-grading-after/evidence/` にコピーし、元と一致することを確かめる。
5. 評価文書の「Spec 4a の評価」に「保存の3課題の評価」の小節を足し、依頼の文面、条件、コマンド、課題ごとの合格・不合格・未測定、不合格の原因、評価の費用、HTML worker の費用、聞き直しの回数、断片の有無を書いてコミットする。費用の計算が変わったことと、採点の対象が違うため前回との増減を判定しないことも書く。

不合格の原因は、保存された設計書と記録を読んで特定する。こちらの読みで合否を変えない。

### Verification

- `AC-14`: 使い捨てのスクリプトで、`result.json` から課題ごとの合格回数と `costUsd` を、`runs.jsonl` から HTML worker の費用と `recheckCalls` を計算し、評価文書と一致すること、`partial` が偽、`autoHtml` が真であることを確かめる。3課題がそれぞれ 2/3 以上かを判定する。届かない場合は、届かなかったと記録して Task 7 に渡す。出力を残す。
- `AC-12`: 9回の操作記録の全行を読み、`type` が `stream_event` の行が0件なら合格。操作記録が見つからない回があれば不合格。回ごとの行数を残す。
- `AC-13`: 依頼の文面を引用し、各実行の `startedAt` が依頼の後で、`maxCostUsd` が依頼された額以下であることを確かめる。
- `AC-15`: 差し替えた回ごとに、元の結果が利用枠か費用の上限で止まったことを示す記録を残す。採点の不合格を差し替えていれば不合格。差し替えがなければ、9回とも最初の実行の結果であることを示す。

## Task 7: Fix once and evaluate again if needed

**Spec and dependencies:** 設計書の「直しと再評価」。Task 6 の記録のコミットが前提。

**Deliverable:** 3課題がそれぞれ 2/3 以上なら、何も変えずに完了とする。

届かなかった場合は、原因を記録から特定し、人に見せて `NEEDS_CONTEXT` を返す。原因が設計書の範囲にあるか、どう直すか、再評価の上限額の答えを `[CONTEXT]` で受け取る。

- 範囲の外なら、直さず、再評価もせず、未達として報告する。
- 範囲にあれば、失敗を再現するテストを足して1回だけ直し、コミットする。採点文を直した場合は、本番の前に Task 5 と同じ9件の試しをやり直す。採点の条件、上限、課題は変えない。
- 3課題の各3回を、Task 6 と同じ手順、ラベル `html-check-and-grading-after-fix` で評価する。判定には、この9回だけを使う。元の結果は消さない。
- 評価文書に「直しと再評価」の小節を足し、原因、変えた内容、結果を書いてコミットする。
- 2回目も届かなければ、それ以上直さずに報告する。

### Verification

- `AC-15`: `git log` と `.sdd/evals/` で、本番の後の直しが1回以内、再評価が1回以内で、判定に直した後の9回だけを使ったことを確かめる。直さない場合は、Task 6 の後の差分が空であることを示す。出力を残す。
- `AC-13`: 再評価か試しのやり直しをした場合は、それぞれの新しい依頼を引用し、実行が依頼の後で、額以下であることを確かめる。実行しない場合は、新しい結果のディレクトリがないことを示す。
- `AC-14`: 再評価をした場合は、Task 6 と同じスクリプトで合格回数、費用、聞き直しの回数を計算し直し、評価文書と一致することを確かめる。しない場合は、Task 6 の結果が 2/3 以上か、範囲の外と人が判断した記録があることを確かめる。
- `AC-19`: 直した場合は全テストを実行し、すべて通った件数を残す。直さない場合は、変更がないことを示す。

## Task 8: Record the outcome and update the roadmap

**Spec and dependencies:** 設計書の「合格の条件」、ロードマップの Spec 4 と Spec 4a の節。Task 7 の完了が前提。

**Deliverable:** 評価文書の「Spec 4a の評価」に「完了の記録」の小節を足し、最後の結果で Spec 4a と Spec 4 を完了か未達のどちらかに記録する。

- 3課題がそれぞれ 2/3 以上で、ほかの受け入れ条件も満たした場合だけ、両方を完了とする。採点の対象を操作記録から保存された設計書に変えた後の結果であることを、評価文書とロードマップの両方に書く。
- Spec 4 の人の確認は、合格済みの結果へのリンクを置き、やり直さない。
- 届かなかった場合は両方を未達とし、残った条件を書き、次に進むかを人が決めることとして残す。
- ロードマップは、Spec 4 と Spec 4a の状態、冒頭の状況の文、次の作業、上限額の未決事項だけを変える。完了なら、次の作業を Spec 5 の設計とする。
- ロードマップの HTML は、`html-docs prepare` の値を使って Markdown とは別に直し、指紋を最後に更新する。このリポジトリの自動作成の設定は変えない。

評価文書とロードマップの Markdown と HTML だけをコミットする。評価文書の前回までの節と、旧設計書、旧計画は変えない。

### Verification

- `AC-16`: 最後の合格回数を `result.json` から計算し直し、評価文書とロードマップの両方の状態、次の作業と照らす。1課題でも 2/3 に届かないのに完了と書くか、採点の対象を変えたことが書かれていなければ不合格。`html-docs check --paths` が `allow` を返すことも確かめ、出力を残す。
- `AC-17`: Task 1 の開始時の `HEAD` からの差分で、`evals/` の変更が採点の2ファイルだけ、`docs/sdd/specs` の変更がロードマップだけ、`docs/sdd/plans` の変更がなく、評価文書の前回までの節に削除や変更がないことを確かめる。出力を残す。
- `AC-14`: 完了の記録の合格回数、費用、聞き直しの回数が、Task 6 か Task 7 の最後のスクリプトの出力と一致することを確かめる。出力を残す。
