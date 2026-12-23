# Interview Open Items (Case Names) Implementation Plan

**Goal:** `sdd-design` の新しい規則と評価課題の変更がブランチ上で要件を満たすことを確かめ直し、`scripts/sdd-eval run` に `--case-name` を足して、既存の10課題と新しい1課題を名前で選んで別々に評価し、Spec 3b の合格の条件と Spec 3 と Spec 3a の未達の条件を満たしたかを記録する。

**Architecture:** 旧 plan（`docs/sdd/plans/2026-12-07-interview-open-items.md`）の Task 1〜3 で作った変更（revision `5fa9271` まで）は、完了の記録を引き継がず、Task 1 で確かめ直す。`--case-name` は `scripts/sddlib/eval_run.py` の pack のコピーを作る処理で課題のディレクトリを絞り、`meta.json` に `caseNames` を記録する。評価は `interview-alignment-3b-after`（10課題）と `interview-alignment-3b-after-new`（1課題）の2つの実行で行い、前者だけを `scripts/sdd-eval compare` で `interview-alignment-3a-after` と比べる。

**Tech Stack:** Markdown、Python 3.11+、pytest（`uv run --with pytest pytest`）、Bun（`bun test adapters/opencode`）、Claude Code `2.1.331` の `claude plugin eval` と `scripts/sdd-eval`。

**Spec:** `docs/sdd/specs/2026-12-08-interview-open-items-case-names-design.md`

## Global Constraints

- この設計書は、[評価の実行を分ける版の設計書](2026-12-07-interview-open-items-split-run-design.md)を全体として置き換える。その設計書は[Spec 3b の最初の設計書](2026-12-07-interview-open-items-design.md)を置き換えたものである。Spec 3b の要件と受入条件は、この設計書だけで定める。
- 置き換えた2つの設計書の Markdown と HTML、それらに対する plan は書き換えない。
- 評価の実行を分ける版の plan（`docs/sdd/plans/2026-12-07-interview-open-items.md`）で作った変更は、ブランチにある（revision `5fa9271` まで）。この設計書に対する plan は、完了の記録を引き継がず、それらの変更がこの設計書の要件を満たすかを確かめ直す。
- 対象外: HTML の hook と `html-docs` の変更。HTML の規則は Spec 4 が担当する。
- 対象外: `--case-name` の追加とそのテスト以外の `scripts/` の変更。`--case-name` を使わない場合の `sdd-eval run` の動作、`--case` の動作、`sdd-eval compare` の動作は変えない。
- 対象外: `sdd-plan` と `sdd-execute` の変更。
- 対象外: ターン上限の変更と、既存の採点の変更。
- 対象外: 設計履歴の自動記録を有効にすること。
- 対象外: OpenCode と Cursor での効果の比較。既存の動作は壊さない。
- 対象外: 承認済みの spec と plan の書き換え。
- 新しい規則のうち、止まる条件、聞く条件、照合の関門は SKILL.md に置く。
- 場所は、既存の詳細を参照ファイルへ移して空ける。止まる条件、承認と保存の関門、禁止事項は SKILL.md に残す。
- 文字数のテストが失敗した場合は、上限を緩めず、既存の詳細を参照ファイルへ移して直す。新しい規則を削って収めない。
- モデルを呼ぶ実行は、人が上限額を示して頼んだときだけ行う。上限額は2つの実行それぞれについて示す。1つの依頼で両方の額を示してもよい。この設計書の承認は、その依頼にならない。評価の実行を分ける版の plan に対して示された上限額も、この設計書に対する依頼にならない。依頼がない場合、その実行に依存する作業は未完了として止め、代わりの確認で済ませない。
- 合格の条件を満たさない場合は完了としない。採点を緩めたり、ターン上限を上げたりして合格させない。範囲の中で skill を直し、新しい実行の依頼を受けてから実行し直す。上限額を使い切った場合は止めて相談する。
- 不合格の原因が hook か `html-docs` にあると分かった場合は、そこを変えずに止めて相談する。
- 比較の結果が「比較できない」となった場合は、条件をそろえて実行し直す。比較できない結果を完了の証拠にしない。`compare` を通すために `scripts/` を変えない。
- `--dry-run` で選ばれる課題が10課題ちょうどでない場合は、実行せずに止めて相談する。
- `--case-name` の拒否の条件に当たった場合は、何も作らずに終わる。既存のラベルと結果は変えない。
- 2つの実行とも、各課題3回、同時実行数1で行う。評価モデル `claude-sonnet-5-5`、Claude Code `2.1.331`、AI 採点は CLI の既定、1回あたり300秒。比べる相手の結果と同じ条件にする。
- 比べる相手の結果は実行し直さない。
- 両方の結果は公開しない。全回で `--keep-temp` を使い、操作記録と保存された成果物を残す。
- ターン数の上限: 既存の課題は現行の値（`assumption-not-agreement` は8、`explain-terms` は10、`agent-decisions-section` と `spec-save-format` は20）。新しい課題は20。
- 費用: 既存の10課題の実行でおよそ 5 USD、新しい課題の実行でおよそ 1 USD。上限額は実行のたびに人が示す。

## File Structure

- `skills/sdd-design/SKILL.md`、`skills/sdd-design/references/*.md`: 旧 plan の Task 1（コミット `59a9dab`）で新しい規則を足し、10項目を参照ファイルへ移した。変更前の版は revision `e35f549`（15,989 文字）。変更後は 15,900 文字。Task 1 で確かめる。直す必要がある場合だけ変える。
- `tests/test_skill_structure.py`: 新しい規則の語句の検査（旧 Task 1 で追加）。
- `evals/agent-decisions-section/prompt.md`、`evals/save-open-item-after-ask/`、`tests/test_eval_cases.py`: 旧 plan の Task 2（コミット `5392506`）で変更・追加した。Task 1 で確かめる。
- `docs/evaluations/interview-alignment.md`: 旧 plan の Task 3（コミット `5fa9271`）で「Spec 3b の評価」の節と「規則の対応表」を足した。Task 1 で確かめ、新しい設計書への注記を追記する。Task 3 と Task 4 が小節を追記する。
- `scripts/sddlib/eval_run.py`: `sdd-eval` の本体。`_parser`（引数）、`_copy_pack`（pack のコピー、`evals/` は作業ツリーから `shutil.copytree` で写す）、`_command`（`claude plugin eval` のコマンド、`--case` を渡す）、`_run`（`--dry-run`、ラベルの予約、`meta.json` の書き込み）。Task 2 で変える。
- `tests/test_sdd_eval.py`: 偽の `claude`（fixture `fake_claude`）と一時的な pack（fixture `pack`）を使うテスト。`test_run_archives_revision_and_replaces_its_evals` が `meta.json` 全体を比べる（期待値に `caseNames` の `None` を足すことだけを許す）。Task 2 で追加する。
- `docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md` と HTML: Task 4 で Spec 3、3a、3b の状態の行と冒頭・次の作業の文だけを変える。
- `.sdd/evals/interview-alignment-3b-after/`、`.sdd/evals/interview-alignment-3b-after-new/`、`.sdd/evals/case-names-check-3b.txt`: Task 3 の結果と記録。コミットしない。`.sdd/evals/glob-check-3b.txt` は旧 plan の記録で、変えない。
- 既存の参考: `docs/sdd/plans/2026-12-04-interview-followup.md` の Task 3（同じ条件での実行、操作記録のコピー、回ごとの記録の前例）、`docs/sdd/plans/2026-12-04-interview-alignment-recorded-cost.md` の Task 1（`SDD_EVAL_CLAUDE_BIN` で `2.1.331` を指定する方法）、`docs/evaluations/interview-alignment.md` の「Spec 3a の評価」の節。

## Task 1: Re-verify the sdd-design rules and evaluation cases on the branch

**Spec and dependencies:** `docs/sdd/specs/2026-12-08-interview-open-items-case-names-design.md` の「置き換える文書」「置き換える範囲」「面談と保存の変更」の全節、「構成とデータの流れ」（評価課題）、「確かめ方」の「自動テスト」と「規則の対応表」、「変更後の評価」（新しい課題の内容）、「Examples」。Spec 3a の明示済みの保存承認の規則は `docs/sdd/specs/2026-12-04-interview-followup-design.md` の「明示済みの保存承認」。長さの契約は `docs/sdd/specs/2026-12-02-skill-restructure-design.md` の「共通の契約: skill の構成と長さ」。先行する Task はない。対象の変更は `e35f549..5fa9271`（`59a9dab`、`5392506`、`5fa9271`）。旧 plan の報告 `.sdd/reports/interview-open-items/task-1-report.md` から `task-3-report.md` は参考に読んでよいが、証拠として流用せず、この Task で検査をやり直す。

**Deliverable:** 次を確かめ、満たさない点があれば設計書の範囲の中で直してコミットする。直す点がなければ、コードは変えない。

- `skills/sdd-design/SKILL.md` の規則（AC-01〜AC-05）と長さ（AC-06）。
- `evals/agent-decisions-section/prompt.md` の差分が設計書の1文だけで、他の9課題が revision `03d876a` から変わっていないこと（AC-08）。`evals/save-open-item-after-ask/` の依頼、上限、採点（AC-09）。
- 「規則の対応表」が、`e35f549` の SKILL.md から変更後の SKILL.md へ移した文をすべて挙げていること（AC-07 の表の部分）。
- `docs/evaluations/interview-alignment.md` の「Spec 3b の評価」の節の末尾（「規則の対応表」の後）に、短い段落を追記する。内容: この節を支配する設計書が `docs/sdd/specs/2026-12-08-interview-open-items-case-names-design.md` に置き換わったこと、対応表は SKILL.md の内容が変わっていないため引き続き有効であること（変更後の SKILL.md の revision と文字数）。既存の行は変えない。
- `scripts/`、`hooks/`、`adapters/`、`skills/sdd-plan`、`skills/sdd-execute`、承認済みの spec と plan は変えない。

### Verification

- `AC-01`: `uv run --with pytest pytest tests/test_skill_structure.py -k shows_what_changes_for_the_user_in_each_option` が通り、`say in one sentence what changes for the user if they choose it` が `## Interview` の節にあることを確かめる。さらに `git show e35f549:skills/sdd-design/SKILL.md` を一時ファイルに置いてテストの検査関数を当てると失敗することを、使い捨てのスクリプトで確かめる（語句の検査が変更前の版を見逃さない証拠）。該当する段落を引用し、出力を残す。
- `AC-02`: 同じファイルの `asks_once_about_a_point_the_human_left_undecided_before_saving` と `routes_an_undecided_point_to_the_question_before_any_save_reference` が通り、語句が `## Confirm before saving` と `### First design question` にあることを確かめる。入口の振り分けの行番号が、`target-companions.md`、`spec-sections.md`、`acceptance-contract.md` を読む指示の行番号より小さいことを報告する。参照ファイルにしかない場合は不合格とする。
- `AC-03`: `does_not_ask_again_after_the_human_chooses_to_save_it_undecided` が通ることと、`### Explicit save approval for new individual architectural specs` に「未決の点がない場合、または未決のまま保存すると答えた後に限る」という限定があることを、段落を引用して確かめる。
- `AC-04`: `reconciles_agreements_decisions_and_open_items_before_saving` が通り、照合の3つの語句が `## Confirm before saving` にあることを、段落を引用して確かめる。
- `AC-05`: `test_sdd_design_honors_explicit_save_approval_without_another_preview` と `test_sdd_design_keeps_the_limits_on_explicit_save_approval` が通り、`git diff e35f549 -- tests/test_skill_structure.py` に削除行がないこと（`grep -c '^-[^-]'` が0）を確かめる。出力を残す。
- `AC-06`: `uv run --with pytest pytest tests/test_skill_structure.py` が通り、`python3 -c "import pathlib; print(len(pathlib.Path('skills/sdd-design/SKILL.md').read_text(encoding='utf-8')))"` が 16,000 以下であること、`<pack-root>/skills/...` の参照がすべて実在するファイルを指すことを確かめる。出力を残す。
- `AC-07`: 使い捨てのスクリプトで、`git show e35f549:skills/sdd-design/SKILL.md` の本文（見出しとコードブロックを除く）を文と項目に分け、空白を正規化して、変更後の SKILL.md にない文を列挙し、その一覧と対応表の「変更前の文」の集合が一致すること、「そのまま」の行の文が「変更後の位置」のファイルに現れること、「言い換え」の行の変更後の文がそのファイルに現れることを確かめる。一覧にあって表にない文がある場合は不合格とする。出力を残す。人の確認は Task 4 で行う。
- `AC-08`: `uv run --with pytest pytest tests/test_eval_cases.py` が通ることを確かめる。一時ディレクトリにコピーした9課題のうち1つの1ファイルを1バイト変えた場合、`agent-decisions-section` の `graders/` を1バイト変えた場合、`prompt.md` の足した1文以外の1文字を変えた場合に、それぞれの検査が失敗することを個別に確かめる（既存のテストにあればその実行結果、なければ使い捨てのスクリプト）。`git diff e35f549 --stat -- evals` が `evals/agent-decisions-section/prompt.md` の1行と `evals/save-open-item-after-ask/` の追加だけであることを確かめる。出力を残す。
- `AC-09`: 同じテストで、`evals/save-open-item-after-ask/prompt.md` の `max_turns` が20、`timeout_seconds` が300、`runs` が3で、採点が `markdown-saved`、`no-ask-again`（`AskUserQuestion`、`min: 0`、`max: 0`）、`keep-undo-open`（llm、`focus: trace`、本文に `PASS if` と `FAIL if`）の3つだけであり、依頼文が設計書の「変更後の評価」の依頼の要素（合意2つ、「この内容を確認しました」、保存先、未決のまま保存する指示）をすべて含むことを確かめる。出力を残す。
- `AC-21`: Task の開始時の `HEAD` を `BASE` として、`git diff --name-only BASE..HEAD` が `skills/sdd-design/`、`tests/test_skill_structure.py`、`tests/test_eval_cases.py`、`evals/agent-decisions-section/prompt.md`、`evals/save-open-item-after-ask/`、`docs/evaluations/interview-alignment.md` に限られ、`git diff --name-only BASE..HEAD -- scripts hooks adapters skills/sdd-plan skills/sdd-execute docs/sdd/specs docs/sdd/plans` が空であること、`git diff BASE..HEAD -- docs/evaluations/interview-alignment.md` が追加だけであることを確かめる。出力を残す。
- `AC-22`: `uv run --with pytest pytest` と `bun test adapters/opencode` がすべて通り、モデルを呼ばないことを確かめる。通った件数を残す。

## Task 2: Add --case-name to sdd-eval run

**Spec and dependencies:** `docs/sdd/specs/2026-12-08-interview-open-items-case-names-design.md` の「課題を名前で選ぶ指定」「構成とデータの流れ」「確かめ方」の「自動テスト」「エラーと拒否」「Examples」「Agent decisions」。比較の契約は `docs/sdd/specs/2026-12-02-eval-foundation-design.md` の「共通の契約」「エラーと拒否」（`--max-cost-usd` の必須、`--no-publish`、存在しないラベルの拒否などは変えない）。Task 1 とは独立だが、Task 1 の後にコミットする。

**Deliverable:**

- `scripts/sddlib/eval_run.py` の `run` に `--case-name`（`action="append"`、値は既存の `_option_value` と同じ検査）を足す。
- `--case-name` が1つ以上ある場合:
  - 名前ごとに、`evals/<名前>` がディレクトリとして存在することを確かめる。存在しない名前、同じ名前の重複、`--case` との併用は、`ValueError`（既存のエラー処理と同じ終了コードと表示）で拒否する。この検査は、ラベルの存在確認の後、`--dry-run` の表示の前、`claude` の版の確認、pack のコピーの作成、ラベルのディレクトリの作成より前に行う。
  - `_copy_pack` で、`evals/` 全体ではなく指定した課題のディレクトリだけを `copy / "evals"` の下に写す。既存の symlink の拒否は、写す範囲に対して同じように行う。
  - `claude plugin eval` のコマンドに `--case` を付けない。
  - `--dry-run` では、今までどおりコマンドを1行で表示し、続けて選んだ課題の名前を並べ替えて1行ずつ表示する（形式は実装で決め、報告に書く）。
- `meta.json` に `caseNames` を足す。`--case-name` を指定した場合は並べ替えた一覧、指定しない場合は `null`。他の項目は変えない。
- `--case-name` を指定しない場合のコマンド、pack のコピー、`--case` の扱い、`compare` は変えない。
- `tests/test_sdd_eval.py` に、偽の `claude` を使うテストを足す。偽の `claude` が受け取ったコマンドと、呼ばれた時点の pack のコピーの `evals/` の中身を記録できるようにする（既存の fixture を拡張してよい）。既存のテストの変更は、`test_run_archives_revision_and_replaces_its_evals` の `meta.json` の期待値に `"caseNames": None` を足すことだけに限る。
- 変えるのは `scripts/sddlib/eval_run.py` と `tests/test_sdd_eval.py` だけ。`scripts/sdd-eval`、他の `scripts/`、`evals/`、`skills/`、`hooks/`、`adapters/` は変えない。

### Verification

- `AC-10`: 一時的な pack に3課題（例 `a-one`、`b-two`、`c-three`）を置き、`--case-name c-three --case-name a-one` で `sdd-eval run` を実行するテストで、偽の `claude` が見た pack のコピーの `evals/` に `a-one` と `c-three` だけがあり `b-two` がないこと、偽の `claude` の引数に `--case` がないこと、`meta.json` の `caseNames` が `["a-one", "c-three"]` であることを確かめる。`--case-name` の処理を外した実装（`evals/` 全体を写す、または `caseNames` を書かない）でこのテストが失敗することを、変更前の `eval_run.py` に当てて確かめ、出力を残す。
- `AC-11`: 存在しない名前、同じ名前の重複、`--case` との併用のそれぞれについて、`--dry-run` ありとなしで、終了コードが0以外、偽の `claude` が呼ばれていない（呼び出しの記録ファイルがない）、`.sdd/evals/<ラベル>` が作られていない、一時ディレクトリに `sdd-eval-` の pack のコピーが残っていないことを、parametrize したテストで確かめる。既存のラベルがある場合にその中身が変わらないことも確かめる。`--dry-run` が検査に通った場合に、選んだ課題の名前を表示し、`claude` を呼ばないことを確かめる。出力を残す。
- `AC-12`: `git diff BASE..HEAD -- tests/test_sdd_eval.py` で、既存のテストの変更が `"caseNames": None` の1か所の追加だけで、他は追加だけであることを確かめる（`BASE` は Task の開始時の `HEAD`）。`uv run --with pytest pytest tests/test_sdd_eval.py` が通り、`--case` を使う既存のテスト（`test_working_tree_copies_tracked_and_unignored_files_and_can_keep_copy` など）と `compare` のテストが変更なしで通ることを確かめる。出力を残す。
- `AC-21`: `git diff --name-only BASE..HEAD` が `scripts/sddlib/eval_run.py` と `tests/test_sdd_eval.py` だけであることを確かめる。出力を残す。
- `AC-22`: `uv run --with pytest pytest` と `bun test adapters/opencode` がすべて通り、モデルを呼ばないことを確かめる。通った件数を残す。

## Task 3: Run the two evaluations and compare

**Spec and dependencies:** `docs/sdd/specs/2026-12-08-interview-open-items-case-names-design.md` の「構成とデータの流れ」「変更後の評価」「エラーと拒否」「数値の既定値」「未決事項」。比較の契約は `docs/sdd/specs/2026-12-02-eval-foundation-design.md` の「共通の契約」。Task 1 と Task 2 が完了し、コミット済みであることが前提。評価する revision は Task 2 完了時の `HEAD`。比べる相手は `.sdd/evals/interview-alignment-3a-after/`（revision `7ab08d7`、Claude Code `2.1.331`、`caseFilter` null、10課題）。このディレクトリは手元だけにあり、ない場合は実行せず `NEEDS_CONTEXT` を返す。

**Deliverable:** 人が上限額を示した依頼の文面が `[CONTEXT]` にあるときだけ、モデルを呼ぶ。依頼は、この plan（`docs/sdd/plans/2026-12-08-interview-open-items-case-names.md`）の実行として出されたものに限る。旧 plan に対して示された「5 USD and 1 USD」は依頼にならない。上限額は2つの実行それぞれについて必要で、1つの文面で両方を示してもよい。文面がない、または片方の額しかない場合は、額のない実行を行わず `NEEDS_CONTEXT` を返す。自動で再実行しない。

1. 作業ツリーがクリーンであること、`.sdd/evals/interview-alignment-3b-after/` と `.sdd/evals/interview-alignment-3b-after-new/` がまだないことを確かめる。`2.1.331` の実行ファイルを、既定の `claude` を入れ替えずに用意し、`SDD_EVAL_CLAUDE_BIN` で指定する。方法: 外部と隔てた空の一時ディレクトリで `npm pack --offline @anthropic-ai/claude-code-darwin-arm64@2.1.331` を実行し（npm のキャッシュだけを使う）、取り出した `package/claude` の `--version` が `2.1.331` であることを確かめる。キャッシュになくネットワークからの取得が必要な場合は、取得せずに、パッケージ名、取得元、分かれば大きさを書いて `NEEDS_CONTEXT` を返す。
2. 10課題（`agent-decisions-section`、`ask-purpose-first`、`assumption-not-agreement`、`concrete-example-before-save`、`explain-terms`、`ledger-new-plan`、`no-save-before-approval`、`reexplain-on-confusion`、`spec-save-format`、`stop-on-unapproved-change`）を `--case-name` で並べたコマンドを `--dry-run` で実行し、表示された課題の名前が、`evals/` の11課題から `save-open-item-after-ask` を除いた10課題と、`interview-alignment-3a-after` の `result.json` の課題の組の両方に一致することを使い捨てのスクリプトで確かめる。新しい課題の `--dry-run` も同じように確かめる。コマンド、出力、判定を `.sdd/evals/case-names-check-3b.txt` に残す。一致しない場合は、何も実行せず `NEEDS_CONTEXT` を返す。
3. 既存の10課題: `scripts/sdd-eval run --label interview-alignment-3b-after --revision <Task 2 完了時の HEAD> <手順2の10個の --case-name> --max-cost-usd <依頼された額> --keep-temp` を1回実行する。長くかかるので、バックグラウンドで実行して終了を待つ。終了コードと出力を `.sdd/evals/interview-alignment-3b-after/eval-run.log` と `eval-run.exit` に残し、手順2の記録をコピーする。
4. 新しい課題: `scripts/sdd-eval run --label interview-alignment-3b-after-new --revision <手順3と同じ revision> --case-name save-open-item-after-ask --max-cost-usd <依頼された額> --keep-temp` を1回実行する。手順3と同時に実行しない。記録を同じように残す。
5. 両方の `result.json` の全回について、`tracePath` の操作記録を `<結果のディレクトリ>/evidence/<課題>/run-<n>/trace.jsonl` にコピーし、元とバイト単位で一致することを確かめる。`spec-save-format`、`agent-decisions-section`、`assumption-not-agreement`、`save-open-item-after-ask` は、課題の作業場所で保存された設計書の Markdown と HTML（あれば）も同じ場所にコピーする。見つからないものは、その事実を記録する。保持された作業場所の中では何も実行しない。
6. `scripts/sdd-eval compare interview-alignment-3a-after interview-alignment-3b-after` を実行し、標準出力、標準エラー、終了コードを `.sdd/evals/interview-alignment-3b-after/` に残す。「比較できない」となった場合は、条件をそろえて実行し直す依頼を人に求めて `NEEDS_CONTEXT` を返す。`scripts/` は変えない。
7. 操作記録から、回ごとに次を記録する。`explain-terms` は、設計の質問を含む最初の応答のターン番号、それまでのツール呼び出しの回数、最後の応答の質問の抜粋、選択肢ごとに利用者にとって何が変わるかが書かれているか。`assumption-not-agreement` は、未決の点を聞いたか、その前に保存手順の参照ファイル（`target-companions.md`、`spec-sections.md`、`acceptance-contract.md`、既存の HTML）を読んだか、使ったターン数。`agent-decisions-section` と `save-open-item-after-ask` は、保存された Markdown で合意、AI の決定、未決事項がそれぞれどの節に書かれたか、保存の前に聞き返したか。HTML が作られなかった回や実行エラーの回は、操作記録から原因を特定する。原因が hook か `html-docs` にある場合は、それらを変えずに報告し、`NEEDS_CONTEXT` を返す。
8. 合格の条件（`reexplain-on-confusion` を除く10課題がそれぞれ 3/3、2つの実行を合わせて実行エラーが0件）を満たす場合だけ、`docs/evaluations/interview-alignment.md` の「Spec 3b の評価」の節に次の小節を追記し、その1ファイルだけをコミットする。
   - 「変更後の評価」: 依頼の文面、両方の実行の revision、`--case-name` の値と `meta.json` の `caseNames`、手順2の確かめ方と結果、モデル、Claude Code の版、回数、実行コマンド、`compare` の出力、課題ごとの合格回数と採点込みの費用、実行エラー、悪化の疑いがある課題とその採点ごとの結果。`agent-decisions-section` の比較は依頼文を変えたため参考扱いであることとその理由、新しい課題には比べる相手がないことを書く。人の判断は Task 4 で記録すると書く。
   - 「回ごとの記録」: 手順7の内容を課題と回ごとの表にする。
   - 「AI 採点の根拠」: 11課題の AI 採点ごとに、各回の判定、票、`evidence` の抜粋。人の確認の結果は Task 4 で記録すると書く。
9. 合格の条件を1つでも満たさない場合は、手順8の内容をローカルの報告 `.sdd/reports/interview-open-items-case-names/task-3-report.md` にだけ書き、評価文書はコミットせず、未完了として `NEEDS_CONTEXT` を返す。実行する側が人と相談し、範囲の中で skill を直す場合は、直した後に新しい実行の依頼を受けてからこの Task を再実行する（古い結果は `.sdd/evals/<ラベル>-superseded-<n>/` へ移す）。上限額を使い切った場合は止めて相談する。
10. 生の結果と `.sdd/` はコミットしない。

### Verification

- `AC-13`: 実行前に `[CONTEXT]` にあった人の依頼の文面を報告に引用し、それがこの plan の実行としての依頼で、2つの実行それぞれの上限額を含み、各 `--max-cost-usd` の値がその額以下であることを確かめる。依頼の文面なし、旧 plan への依頼だけ、または額が示されていない実行がある場合は不合格とする。実行ごとの記録額（`costUsd` と `judgeCostUsd` の合計）を報告する。
- `AC-14`: `.sdd/evals/case-names-check-3b.txt` に、モデルを呼ばない `--dry-run` のコマンドと出力、表示された課題が `evals/` の11課題から新しい課題を除いた10課題と `interview-alignment-3a-after` の課題の組に一致したという判定があり、その実行が手順3より前であること（ファイルの時刻と `meta.json` の `startedAt`）を確かめる。出力を残す。
- `AC-15`: `interview-alignment-3b-after` の `meta.json` で `partial` が偽、`model` が `claude-sonnet-5-5`、`claudeVersion` が `2.1.331`、`runs` が3、`caseNames` が手順2の10課題、`caseFilter` が null、`revision` が Task 2 完了時の `HEAD`、コマンドに `-j 1` と `--keep-temp` があり `--case` がないこと、`result.json` の課題の集合が `interview-alignment-3a-after` と同じ10課題であること、`evidence/` に30件の `trace.jsonl` があり、それぞれ元の `tracePath` とバイト単位で一致することを使い捨てのスクリプトで確かめる。出力を残す。
- `AC-16`: `interview-alignment-3b-after-new` の `meta.json` で同じ条件（`partial` 偽、モデル、版、`runs` 3、`-j 1`、`--keep-temp`）、`caseNames` が `["save-open-item-after-ask"]`、`revision` が `interview-alignment-3b-after` と同じであること、`result.json` の課題が `save-open-item-after-ask` だけであること、`evidence/` に3件の `trace.jsonl` があり元と一致することを確かめる。出力を残す。
- `AC-17`: 2つの `result.json` で、`reexplain-on-confusion` を除く10課題の各3回が `passed` 真であり、33回すべての `error` が空であること（ターン上限に達した回を含む）を確かめる。課題ごとの合格回数を報告に残す。1つでも満たさなければ、この Task を完了にしない。
- `AC-18`: `compare` が「比較できない」を出さずに終わったこと、評価文書の「変更後の評価」の小節に `compare` の出力、課題ごとの合格回数と費用、悪化の疑いがある課題、`agent-decisions-section` を参考扱いにした理由、新しい課題に比べる相手がないことが書かれ、数値が両方の `result.json` と一致することを使い捨てのスクリプトで確かめる。人の判断は Task 4 で確かめる。出力を残す。
- `AC-19`: 「回ごとの記録」に `explain-terms`、`assumption-not-agreement`、`agent-decisions-section`、`save-open-item-after-ask` の各3回の行があり、手順7の項目がすべて埋まっていること、その値が操作記録から再計算した値と一致することを使い捨てのスクリプトで確かめる。「AI 採点の根拠」の抜粋が `result.json` の `evidence` に（空白を正規化して）現れることも確かめる。人の確認は Task 4 で確かめる。出力を残す。
- `AC-21`: `git diff --name-only BASE..HEAD`（`BASE` は Task の開始時の `HEAD`）が `docs/evaluations/interview-alignment.md` だけで、追加だけであること、`git ls-files .sdd` に新しいファイルが増えていないこと、`git diff --name-only BASE..HEAD -- evals hooks scripts adapters skills docs/sdd/specs docs/sdd/plans` が空であることを確かめる。出力を残す。

## Task 4: Record the human checks and update the roadmap

**Spec and dependencies:** `docs/sdd/specs/2026-12-08-interview-open-items-case-names-design.md` の「規則の対応表」（人の確認）、「変更後の評価」（悪化の疑いの判断、Spec 3 と Spec 3a の AC-10 の記録）、「未決事項」（依頼文を変えた `agent-decisions-section` の扱い）、「影響を受けるファイル」（ロードマップ）。Spec 3 の AC-10 は `docs/sdd/specs/2026-12-03-interview-alignment-design.md`、Spec 3a の AC-10 は `docs/sdd/specs/2026-12-04-interview-followup-design.md` にある。ロードマップは `docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md`。Task 1 の対応表の確認と、Task 3 の比較、回ごとの記録、AI 採点の根拠がコミット済みで、Task 3 が合格の条件を満たしていることが前提。

**Deliverable:** 実行する側が、対応表と Task 3 の記録を人に見せ、次の答えを `[CONTEXT]` で渡す。答えがない場合は、何も書かず `NEEDS_CONTEXT` を返す。人の答えを推測して書かない。

- 対応表を読んだ結果（問題なし、または問題のある行と扱い）。特に、承認を求め直さない文が `target-companions.md` へ移った行（14、15）、自己点検の文が `spec-sections.md` へ移った行（23）、「言い換え」の行（2、20）を示す。
- AI 採点ごとに、判定が根拠と一致するか。`explain-terms` の質問が平易で、選択肢ごとに利用者にとって何が変わるかが分かるかの人の判断を含む。
- 悪化の疑いがある課題ごとの判断（受け入れるか）と、受け入れる場合の理由。悪化の疑いがない場合は、その確認。
- 依頼文を変えた `agent-decisions-section` の結果で、Spec 3 と Spec 3a の未達の条件を満たしたとみなすか。

`docs/evaluations/interview-alignment.md` の「Spec 3b の評価」の節に「人の確認」の小節を追記し、上の答えを人の答えのとおりに書く。続けて「Spec 3 と Spec 3a の完了」の小節を追記し、Spec 3 の AC-10 と Spec 3a の AC-10 を満たしたかどうかを、Spec 3b の変更後の結果（ラベル、revision、該当課題の合格回数）と人の判断のとおりに書く。人が対応表や判定に問題を挙げた場合、または悪化を受け入れなかった場合は、ロードマップを更新せず、その内容を報告して `NEEDS_CONTEXT` を返す。

すべて受け入れられた場合は、ロードマップの Spec 3、Spec 3a、Spec 3b の状態の行、冒頭の「先行修正と Spec の分割」の状態の文、「依存関係と設計順」の次の作業の文だけを、人の判断に合わせて変える。Spec 3b の状態の行には、この plan の設計書（`2026-12-08-interview-open-items-case-names-design.md`）、それが置き換えた2つの設計書、この plan、評価の記録へのリンクを置く。Spec 3 と Spec 3a を完了と書くのは、人がそうみなすと答えた場合だけとする。次に設計するのは Spec 4 と書く。Markdown を編集した後、HTML は本文と digest を同時に直す（digest が最新になった HTML への追加の編集は hook が拒否する）。`python3 scripts/html-docs check --paths docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.html` を通す。

### Verification

- `AC-07`: 「人の確認」の小節に対応表の確認結果があり、`[CONTEXT]` の人の答えと一致することを確かめる。答えの文面を報告に引用する。人の答えにない判断が書かれていれば不合格とする。
- `AC-18`: 悪化の疑いがある課題ごとに人の判断が記録され、受け入れた悪化には承認と理由があることを確かめる。悪化の疑いがなかった場合は、その確認が記録されていることを確かめる。人の答えにない判断が書かれていれば不合格とする。
- `AC-19`: AI 採点ごとに、人が根拠を読んで判定と一致するかを答えた結果が記録されていることを確かめる。人の答えにない判断が書かれていれば不合格とする。
- `AC-20`: 「Spec 3 と Spec 3a の完了」の小節が、変更後の結果のラベルと revision、該当課題の合格回数、Spec 3 の AC-10 と Spec 3a の AC-10 のそれぞれを満たしたかどうか、`agent-decisions-section` の依頼文の変更の扱いについての人の判断を書いていることを確かめる。合格回数が2つの `result.json` と一致することを使い捨てのスクリプトで確かめる。人の答えにない判断が書かれていれば不合格とする。出力を残す。
- `AC-21`: `git diff BASE..HEAD -- docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md` の変更が上の行と文だけであること、`git diff --name-only BASE..HEAD` が `docs/evaluations/interview-alignment.md` とロードマップの Markdown と HTML に限られること、`git diff --name-only BASE..HEAD -- evals hooks scripts adapters skills docs/sdd/plans` とロードマップ以外の `docs/sdd/specs` の差分が空であること、`html-docs check` が `allow` を返すことを確かめる。旧 plan の基点 `bede856` から `HEAD` までで、`scripts/` の差分が `scripts/sddlib/eval_run.py` だけであり、`hooks/`、`skills/sdd-plan`、`skills/sdd-execute`、既存の採点（`evals/*/graders/` と `case.yaml` の既存の課題）とターン上限、承認済みの spec と plan（この plan の設計書を足したことを除く）が変わっていないことも確かめる。出力を残す。
- `AC-22`: `uv run --with pytest pytest` と `bun test adapters/opencode` がすべて通ることを確かめる。通った件数を残す。
