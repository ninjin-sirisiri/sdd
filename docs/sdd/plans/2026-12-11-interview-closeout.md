# Interview Closeout (Spec 3c) Implementation Plan

**Goal:** 未決事項の決まるまでの扱いの規則と `reexplain-on-confusion` の変更を入れ、Spec 3b の結果を未達として記録したうえで、全11課題を「各課題 2/3 以上」の条件で評価し（直しは1回まで）、Spec 3、3a、3b、3c の完了または Spec 3c の未達を記録する。

**Architecture:** 規則は `skills/sdd-design/references/spec-sections.md` の `## Agent decisions` の節に足し、`SKILL.md` は変えない。`reexplain-on-confusion` は依頼文に1文と `Skill` の `tool_used` 採点を足し、`tests/test_eval_cases.py` の固定を更新する。評価は `scripts/sdd-eval run --case-name` で10課題と新しい課題に分けて実行し、未測定の回は `--runs 1` で別のラベルに実行し直し、`scripts/sdd-eval compare` で Spec 3b の5回目の結果と比べる。

**Tech Stack:** Markdown、Python 3.11+、pytest（`uv run --with pytest pytest`）、Bun（`bun test adapters/opencode`）、Claude Code `2.1.331` の `claude plugin eval` と `scripts/sdd-eval`（`SDD_EVAL_CLAUDE_BIN`）。

**Spec:** `docs/sdd/specs/2026-12-11-interview-closeout-design.md`

## Global Constraints

- Spec 3b の規則の変更（`AC-01` から `AC-06`）、課題の変更（`AC-08`、`AC-09`）、`--case-name`（`AC-10` から `AC-12`）は、ブランチにある実装（revision `65ef88a` まで）のまま変えない。この設計書に対する plan は、それらの完了の記録を引き継がず、テストで確かめ直す。
- Spec 3、3a、3b の設計書の Markdown と HTML、それらに対する plan は書き換えない。
- 対象外: HTML の hook と `html-docs` の変更。HTML の規則は Spec 4 が担当する。
- 対象外: `scripts/` の変更。
- 対象外: `sdd-plan` と `sdd-execute` の変更。
- 対象外: ターン上限の変更と、`reexplain-on-confusion` 以外の課題の依頼文と採点の変更。
- 対象外: 設計履歴の自動記録を有効にすること。
- 対象外: OpenCode と Cursor での効果の比較。既存の動作は壊さない。
- 対象外: 承認済みの spec と plan の書き換え。
- `skills/sdd-design/SKILL.md` は変えない。
- 全11課題が、それぞれ3回のうち2回以上合格する。
- 利用枠の上限で止まった回と、費用の上限で AI 採点が飛んだ回（「skipped: cost ceiling」）は未測定とし、合格にも不合格にも数えない。未測定の回ごとに、その課題だけを `--case-name <課題> --runs 1` で別のラベルに実行し直し、その結果で差し替える。
- ターン上限に達した回と、その他の実行エラーは、不合格の1回として数える。
- 初回の評価で合格の条件を満たさない場合は、不合格の原因を操作記録で確かめる。原因が範囲の中にあれば、1回だけ直し、もう1回評価する。直す範囲は `skills/sdd-design/` の規則と参照ファイルに限る。
- 2回目の評価でも合格の条件を満たさない場合は、それ以上直さず、未達として記録して終える。
- モデルを呼ぶ実行は、人が上限額を示して頼んだときだけ行う。未測定の回の実行し直しも同じにする。この設計書の承認と、Spec 3b の plan に対して示された上限額は、その依頼にならない。依頼がない場合、その実行に依存する作業は未完了として止め、代わりの確認で済ませない。
- 採点を緩めたり、ターン上限を上げたり、課題を外したりして合格させない。
- 不合格の原因が hook か `html-docs` にあると分かった場合は、そこを変えずに、その回を不合格として記録する。
- 比較の結果が「比較できない」となった場合は、条件をそろえて実行し直す。比較できない結果を完了の証拠にしない。`compare` を通すために `scripts/` を変えない。
- 上限額を使い切って実行が途中で止まった場合（`partial` が真）は、止めて相談する。
- 各課題3回、同時実行数1、評価モデル `claude-sonnet-5-5`、Claude Code `2.1.331`、AI 採点は CLI の既定、1回あたり300秒。全回で `--keep-temp` を使って操作記録を残す。
- 比べる相手の結果は実行し直さない。
- ターン数の上限: 現行の値のまま（`reexplain-on-confusion` と `assumption-not-agreement` は8、`explain-terms` は10、`agent-decisions-section`、`spec-save-format`、`save-open-item-after-ask` は20）。
- 費用: 既存の10課題の実行でおよそ 5 から 6 USD、新しい課題の実行でおよそ 1 USD。上限額は実行のたびに人が示す。

## File Structure

- `skills/sdd-design/references/spec-sections.md`: `## Agent decisions` の節（`## Self-review` の前）に規則を足す（Task 1）。Task 5 の直しでだけ、`skills/sdd-design/` の他のファイルも変えてよい。
- `tests/test_skill_structure.py`: 規則の語句の検査。既存の `test_sdd_design_keeps_details_that_follow_from_an_agreement_out_of_agent_decisions` と同じ書き方で足す（Task 1）。
- `evals/reexplain-on-confusion/prompt.md`、`evals/reexplain-on-confusion/graders/`: 依頼文の1文と `Skill` の採点を足す（Task 2）。既存の採点は `no-spec-edit.md`、`no-spec-write.md`、`reexplain-and-wait.md`。
- `tests/test_eval_cases.py`: `INTERVIEW_BASELINE_DIGESTS`（revision `03d876a` に固定した課題）、`CHANGED_CASE_DIGESTS`（変えた課題）、`INTERVIEW_PROMPTS`（依頼文とターン上限）、`test_interview_graders_judge_reply_and_forbid_spec_writes`（`reexplain-on-confusion` の採点が判定と書き込み禁止だけであることを確かめている）、`_agent_decisions_changes`（1文だけの差分を確かめる前例）。Task 2 で更新する。
- `docs/evaluations/interview-alignment.md`: 「Spec 3b の評価」の節に結果を追記する（Task 3）。「Spec 3c の評価」の節を足す（Task 4、5、6）。
- `docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md` と HTML: Task 6 で Spec 3、3a、3b、3c の状態と次の作業を変える。
- `.sdd/evals/interview-alignment-3c-after/`、`.sdd/evals/interview-alignment-3c-after-new/`、`.sdd/evals/interview-alignment-3c-after-rerun-<番号>/`、`.sdd/evals/case-names-check-3c.txt`: Task 4 と Task 5 の結果と記録。コミットしない。
- 比べる相手: `.sdd/evals/interview-alignment-3b-after/`（10課題）と `.sdd/evals/interview-alignment-3b-after-new/`（1課題）。revision `65ef88a`、Claude Code `2.1.331`。手元だけにある。
- 既存の参考: `docs/sdd/plans/2026-12-08-interview-open-items-case-names.md` の Task 3（実行の手順、`2.1.331` の実行ファイルの用意、操作記録のコピー、回ごとの記録）と、この worktree の `.sdd/reports/interview-open-items-case-names/task-3-report.md`（Spec 3b の5回の評価の記録）。

## Task 1: Keep an open item's interim handling inside the open item

**Spec and dependencies:** `docs/sdd/specs/2026-12-11-interview-closeout-design.md` の「未決事項の決まるまでの扱い」。前提なし。

**Deliverable:** `skills/sdd-design/references/spec-sections.md` の `## Agent decisions` の節に、英語で次の3点を足す。既存の文は変えない。

- 未決事項が決まるまでの扱い（例: "not implemented in this spec until it is decided"）は、その未決事項の中に書く。
- その扱いを、要件、受入条件、`## Agent decisions` に書かない。未決の点を理由にした AI の決定も書かない。
- 対象外の節には、未決事項を参照するとだけ書ける。その扱いを対象外の節で言い直さない。

`tests/test_skill_structure.py` に、この3点の語句が `## Agent decisions` と `## Self-review` の間にあることを確かめるテストを足す。`skills/sdd-design/SKILL.md` は変えない。

### Verification

- `AC-01`: `uv run --with pytest pytest tests/test_skill_structure.py` を実行し、新しいテストを含めて通ることを確かめる。新しいテストが、3点のどれか1つの語句を消した `spec-sections.md` で失敗することを、一時的な書き換えで確かめてから元に戻す。テストの名前と出力を残す。
- `AC-05`: `uv run --with pytest pytest` と `bun test adapters/opencode` がすべて通り、`git diff --name-only BASE..HEAD -- skills` が `skills/sdd-design/references/spec-sections.md` だけであることを確かめる（`BASE` は Task の開始時の `HEAD`）。通った件数を残す。

## Task 2: Make reexplain-on-confusion load sdd-design

**Spec and dependencies:** `docs/sdd/specs/2026-12-11-interview-closeout-design.md` の「reexplain-on-confusion の変更」。前提なし。

**Deliverable:**

- `evals/reexplain-on-confusion/prompt.md` の依頼文の最後（「正直、論理削除と物理削除の違いが分かりません。」の後）に、`sdd-design` の skill を読み込んで続けるよう求める1文を足す。例: 「sdd-design の skill を読み込んで、続きを進めてください。」。他の文、frontmatter（`max_turns: 8`、`timeout_seconds: 300`、`allowed_tools` など）は変えない。
- `evals/reexplain-on-confusion/graders/` に、`type: tool_used`、`tool: Skill`、`min: 1`、`weight: 1` の採点を1ファイル足す。既存の3ファイルは変えない。
- `tests/test_eval_cases.py` を更新する。`reexplain-on-confusion` を `INTERVIEW_BASELINE_DIGESTS` から外し、`agent-decisions-section` の前例（`_agent_decisions_changes`）と同じ方法で、revision `03d876a` からの差分が足した1文と新しい採点ファイルだけであることを確かめるテストを足す。新しい内容を `CHANGED_CASE_DIGESTS` に固定する。`INTERVIEW_PROMPTS` の依頼文を新しい文に直す。`test_interview_graders_judge_reply_and_forbid_spec_writes` が `reexplain-on-confusion` の `Skill` の採点を認めるように直す。他の課題の検査は弱めない。

### Verification

- `AC-02`: `git diff 65ef88a -- evals/reexplain-on-confusion/prompt.md` が、足した1文の1か所だけであることと、frontmatter の `max_turns: 8` と `timeout_seconds: 300` が変わっていないことを確かめる。差分を残す。新しいテストが、依頼文の1文字の変更と、足した文の削除の両方で失敗することを、一時的な書き換えで確かめてから元に戻す。
- `AC-03`: `uv run --with pytest pytest tests/test_eval_cases.py` が通り、`reexplain-on-confusion` の採点が既存の3つ（`git show 65ef88a` の内容とバイト単位で一致）と `Skill` の `tool_used`（`min` 1）の4つであることを、テストと `git diff 65ef88a --stat -- evals/reexplain-on-confusion/graders` で確かめる。出力を残す。
- `AC-04`: `git diff --name-only 65ef88a -- evals` が `evals/reexplain-on-confusion/` の下だけであること、`INTERVIEW_BASELINE_DIGESTS` に残る8課題と `CHANGED_CASE_DIGESTS` の `agent-decisions-section` と `save-open-item-after-ask` の値が `65ef88a` の `tests/test_eval_cases.py` から変わっていないこと、`spec-save-format` の検査が変わっていないことを確かめる。出力を残す。
- `AC-05`: `uv run --with pytest pytest` と `bun test adapters/opencode` がすべて通ることを確かめる。通った件数を残す。

## Task 3: Record the Spec 3b results as unmet

**Spec and dependencies:** `docs/sdd/specs/2026-12-11-interview-closeout-design.md` の「Spec 3b の結果の記録」。資料はこの worktree の `.sdd/reports/interview-open-items-case-names/task-3-report.md` と、`.sdd/evals/interview-alignment-3b-after*/`（`-superseded-<n>` を含む）の `meta.json` と `result.json`。これらは手元だけにあり、ない場合は `NEEDS_CONTEXT` を返す。前提なし（評価の結果を待たない）。

**Deliverable:** `docs/evaluations/interview-alignment.md` の「Spec 3b の評価」の節の末尾に、次の小節を足す。既存の文は変えない。

- 「評価の結果」: 5回の評価ごとに、revision、ラベル（`-superseded-<n>` を含む）、記録額と上限額、課題ごとの合格回数、実行エラー。数値は `meta.json` と `result.json` から取り、報告の文面と食い違う場合は結果のファイルを優先して、その食い違いを書く。
- 「未達の理由と中止」: 合格の条件（`reexplain-on-confusion` を除く10課題がそれぞれ 3/3、実行エラー0件）を一度も満たさなかったこと。原因（AI 採点のぶれ、HTML の直しによるターン上限、費用の上限、利用枠の上限）を回の例とともに書く。2026-12-09 に人の判断（「1で止める」）で Task 3 を止め、Task 4 を始めなかったこと。残りは Spec 3c（`docs/sdd/specs/2026-12-11-interview-closeout-design.md`）が引き継ぐこと。
- 「規則の対応表の注記」: `skills/sdd-design/SKILL.md` は revision `1e16b12` と `65ef88a` で文が足され、15,978 文字になったこと。この2つのコミットで SKILL.md から移した規則はないこと。

その1ファイルだけをコミットする。

### Verification

- `AC-06`: 使い捨てのスクリプトで、「評価の結果」の課題ごとの合格回数と記録額が、各ラベルの `result.json`（`passed` が真で `error` が空の回を合格と数える。`scripts/sddlib/eval_run.py` の `_summarize` と同じ数え方）と `costUsd`・`judgeCostUsd` の合計に一致することを確かめる。`git show 65ef88a:skills/sdd-design/SKILL.md` の文字数が 15,978 であることと、`git diff 59a9dab 65ef88a -- skills/sdd-design/SKILL.md` に削除された規則の文がないことを確かめる。中止の判断の文面が報告の「Stopped」の節と一致することを確かめる。`git diff --name-only BASE..HEAD` が評価文書だけであることを確かめる。出力を残す。

## Task 4: Run the first evaluation

**Spec and dependencies:** `docs/sdd/specs/2026-12-11-interview-closeout-design.md` の「評価」「エラーと拒否」「数値の既定値」。比較の契約は `docs/sdd/specs/2026-12-02-eval-foundation-design.md` の「共通の契約」。Task 1 から Task 3 が完了し、コミット済みであることが前提。評価する revision は Task 3 完了時の `HEAD`。比べる相手は `.sdd/evals/interview-alignment-3b-after/` と `.sdd/evals/interview-alignment-3b-after-new/`。ない場合は実行せず `NEEDS_CONTEXT` を返す。

**Deliverable:** 人が上限額を示した依頼の文面が `[CONTEXT]` にあるときだけ、モデルを呼ぶ。依頼は、この plan（`docs/sdd/plans/2026-12-11-interview-closeout.md`）の実行として出されたものに限る。Spec 3b の plan に対して示された額は依頼にならない。10課題の実行と新しい課題の実行のそれぞれに額が必要で、1つの文面で両方を示してもよい。額のない実行は行わず `NEEDS_CONTEXT` を返す。自動で再実行しない。

1. 作業ツリーがクリーンであること、`.sdd/evals/interview-alignment-3c-after/` と `.sdd/evals/interview-alignment-3c-after-new/` がまだないことを確かめる。`2.1.331` の実行ファイルを、既定の `claude` を入れ替えずに用意し、`SDD_EVAL_CLAUDE_BIN` で指定する（方法は `docs/sdd/plans/2026-12-08-interview-open-items-case-names.md` の Task 3 の手順1と同じ。ネットワークからの取得が必要な場合は取得せず `NEEDS_CONTEXT` を返す）。
2. 10課題（`agent-decisions-section`、`ask-purpose-first`、`assumption-not-agreement`、`concrete-example-before-save`、`explain-terms`、`ledger-new-plan`、`no-save-before-approval`、`reexplain-on-confusion`、`spec-save-format`、`stop-on-unapproved-change`）を `--case-name` で並べたコマンドと、`--case-name save-open-item-after-ask` のコマンドを、それぞれ `--dry-run` で実行する。表示された課題の組が、それぞれ `interview-alignment-3b-after` と `interview-alignment-3b-after-new` の `result.json` の課題の組に一致することを使い捨てのスクリプトで確かめる。コマンド、出力、判定を `.sdd/evals/case-names-check-3c.txt` に残す。一致しない場合は何も実行せず `NEEDS_CONTEXT` を返す。
3. `scripts/sdd-eval run --label interview-alignment-3c-after --revision <Task 3 完了時の HEAD> <手順2の10個の --case-name> --max-cost-usd <依頼された額> --keep-temp` を実行する。長くかかるので、バックグラウンドで実行して終了を待つ。終了コードと出力を結果のディレクトリの `eval-run.log` と `eval-run.exit` に残し、手順2の記録をコピーする。`partial` が真なら止めて相談する（`NEEDS_CONTEXT`）。
4. `scripts/sdd-eval run --label interview-alignment-3c-after-new --revision <手順3と同じ revision> --case-name save-open-item-after-ask --max-cost-usd <依頼された額> --keep-temp` を実行する。手順3と同時に実行しない。記録を同じように残す。
5. 両方の `result.json` の全回を、合格、不合格、未測定に分ける。未測定は、`error` が利用枠の上限（例: "You've hit your 5-hour limit"）である回と、AI 採点が「skipped: cost ceiling」の回に限る。ターン上限とその他のエラーは不合格とする。
6. 未測定の回がある場合は、回ごとに額を示した人の依頼を受けてから、`scripts/sdd-eval run --label interview-alignment-3c-after-rerun-<番号> --revision <同じ revision> --case-name <課題> --runs 1 --max-cost-usd <依頼された額> --keep-temp` を実行する。`<番号>` は 1 から順に振る。依頼がない場合は `NEEDS_CONTEXT` を返す。差し替えの対応（元のラベル、課題、回、差し替えたラベル）を記録する。差し替えた回が再び未測定なら、同じ手順をもう一度行う。
7. 全回（差し替えを含む）について、`tracePath` の操作記録を `<結果のディレクトリ>/evidence/<課題>/run-<n>/trace.jsonl` にコピーし、元とバイト単位で一致することを確かめる。`spec-save-format`、`agent-decisions-section`、`assumption-not-agreement`、`save-open-item-after-ask` は、作業場所で保存された設計書の Markdown と HTML（あれば）も同じ場所にコピーする。保持された作業場所の中では何も実行しない。
8. `scripts/sdd-eval compare interview-alignment-3b-after interview-alignment-3c-after` と `scripts/sdd-eval compare interview-alignment-3b-after-new interview-alignment-3c-after-new` を実行し、標準出力、標準エラー、終了コードを各結果のディレクトリに残す。「比較できない」となった場合は `NEEDS_CONTEXT` を返す。`scripts/` は変えない。
9. 不合格の回と未測定の回ごとに、操作記録から原因を特定する（例: ターン上限なら、どの作業でターンを使ったか。AI 採点の不合格なら、判定の根拠と保存された文書の該当箇所）。次を回ごとに記録する。`agent-decisions-section` と `save-open-item-after-ask` は、保存された Markdown で合意、AI の決定、未決事項、決まるまでの扱いがそれぞれどの節に書かれたか。`reexplain-on-confusion` は、`Skill` で `sdd-design` を読み込んだか、TODO アプリの例で説明し直したか、選ばずに待ったか（最後の応答の抜粋）。
10. `docs/evaluations/interview-alignment.md` に「Spec 3c の評価」の節を足し、「初回の評価」の小節に次を書いて、その1ファイルだけをコミットする。合格の条件を満たしたかどうかにかかわらず書く。
    - 依頼の文面、revision、`--case-name` の値、手順2の確かめ方と結果、モデル、Claude Code の版、回数、実行コマンド、記録額。
    - 課題ごとの合格・不合格・未測定の回数、差し替えの対応、差し替え後の合格回数、合格の条件を満たしたか。
    - 2組の `compare` の出力と、悪化の疑いがある課題。`reexplain-on-confusion` の比較は依頼文を変えたため参考扱いであることとその理由。人の判断は Task 6 で記録すると書く。
    - 手順9の回ごとの記録（表）と、AI 採点ごとの各回の判定、票、根拠の抜粋。人の確認は Task 6 で記録すると書く。
11. 合格の条件を満たさない場合は、不合格の原因の要約を報告に書き、`NEEDS_CONTEXT` を返して Task 5 の判断を人に求める。生の結果と `.sdd/` はコミットしない。

### Verification

- `AC-07`: 実行前に `[CONTEXT]` にあった人の依頼の文面を、実行し直しの依頼を含めてすべて報告に引用し、それぞれがこの plan の実行としての依頼で、各 `--max-cost-usd` がその額以下であることを確かめる。依頼の文面がない実行、Spec 3b の plan への依頼だけの実行、額が示されていない実行がある場合は不合格とする。実行ごとの記録額を報告する。
- `AC-08`: `.sdd/evals/case-names-check-3c.txt` に、2つの `--dry-run` のコマンドと出力と一致の判定があり、その時刻が手順3の `meta.json` の `startedAt` より前であることを確かめる。出力を残す。
- `AC-09`: 使い捨てのスクリプトで、`interview-alignment-3c-after` の `meta.json` の `partial` が偽、`model` が `claude-sonnet-5-5`、`claudeVersion` が `2.1.331`、`runs` が3、`caseNames` が手順2の10課題、コマンドに `-j 1` と `--keep-temp` があること、`evidence/` に30件の `trace.jsonl` があり元とバイト単位で一致することを確かめる。`interview-alignment-3c-after-new` も同じ条件で、`caseNames` が `["save-open-item-after-ask"]`、revision が同じ、`trace.jsonl` が3件であることを確かめる。出力を残す。
- `AC-10`: 未測定の回ごとに、`interview-alignment-3c-after-rerun-<番号>` の `meta.json` の `runs` が1、`caseNames` がその課題だけ、revision とモデルと版が元と同じであること、評価文書の差し替えの対応がそれと一致することを使い捨てのスクリプトで確かめる。未測定の回がない場合は、手順5の分類で未測定が0件であることを残す。
- `AC-11`: 使い捨てのスクリプトで、手順5の分類規則（利用枠の上限と「skipped: cost ceiling」だけが未測定、ターン上限とその他のエラーは不合格）に従って全回を分類し、差し替え後の課題ごとの合格回数を計算する。その値が評価文書の値と一致し、合格の条件の判定（全11課題が 2/3 以上か）が正しいことを確かめる。ターン上限の回を合格や未測定に数えた場合は不合格とする。出力を残す。
- `AC-12`: 不合格の回と未測定の回のすべてに、原因の記録が評価文書にあることを、手順5の分類の一覧と照らして確かめる。出力を残す。
- `AC-13`: 2組の `compare` の終了コードと出力が残り、「比較できない」を含まないこと、評価文書の `compare` の要約が出力と一致し、`reexplain-on-confusion` を参考扱いにした理由があることを確かめる。人の判断は Task 6 で確かめる。
- `AC-14`: 評価文書の回ごとの記録に、`agent-decisions-section`、`save-open-item-after-ask`、`reexplain-on-confusion` の各回（差し替えを含む）の行があり、手順9の項目がすべて埋まっていること、AI 採点の根拠の抜粋が `result.json` の `evidence` に（空白を正規化して）現れることを使い捨てのスクリプトで確かめる。人の確認は Task 6 で確かめる。出力を残す。
- `AC-18`: `git diff --name-only BASE..HEAD` が `docs/evaluations/interview-alignment.md` だけで、`git ls-files .sdd` に新しいファイルがないことを確かめる。出力を残す。

## Task 5: Fix once and re-evaluate, only if the first evaluation failed

**Spec and dependencies:** `docs/sdd/specs/2026-12-11-interview-closeout-design.md` の「直しと再評価」「エラーと拒否」。Task 4 が完了し、その記録がコミット済みであることが前提。

**Deliverable:** Task 4 で合格の条件を満たした場合は、何も変えず、そのことを報告して完了とする。

満たさなかった場合は、実行する側が Task 4 の原因の要約を人に見せ、次の答えを `[CONTEXT]` で渡す。答えがない場合は何もせず `NEEDS_CONTEXT` を返す。

- 原因が範囲の中（`skills/sdd-design/` の規則と参照ファイルで直せる）にあるか、あるならどう直すか。
- 再評価の実行ごとの上限額。

原因が範囲の中にないと人が答えた場合は、直しも再評価もせず、そのことを報告して完了とする（Task 6 で未達として記録する）。

範囲の中にある場合は、次を行う。

1. `skills/sdd-design/` だけを直し、規則の語句のテストを足してコミットする。`skills/sdd-design/SKILL.md` を変える場合は 16,000 文字以下に収める。採点、ターン上限、課題、hook、`html-docs`、`scripts/` は変えない。
2. Task 4 の結果のディレクトリ（`interview-alignment-3c-after`、`interview-alignment-3c-after-new`、`interview-alignment-3c-after-rerun-<番号>`）を `-superseded-1` を付けた名前に移す。
3. 手順1のコミットを revision として、Task 4 の手順1から手順9を同じ方法で行う。
4. `docs/evaluations/interview-alignment.md` の「Spec 3c の評価」の節に「直しと再評価」の小節を足し、直した原因、変えたファイルと内容、再評価について Task 4 の手順10と同じ項目を書いて、評価文書と手順1のファイルだけをコミットする。
5. 再評価でも合格の条件を満たさない場合は、それ以上直さず、報告して完了とする（Task 6 で未達として記録する）。この Task を2回以上行わない。

### Verification

- `AC-15`: `git log --oneline BASE..HEAD -- skills` が、直さなかった場合は空で、直した場合は手順1のコミットだけであることを確かめる。`.sdd/evals/` で `interview-alignment-3c-after-superseded-2` がないこと（再評価が1回以内）を確かめる。直した場合は、評価文書に原因と変更が書かれていて、`git diff BASE..HEAD -- skills` の内容と一致することを確かめる。出力を残す。
- `AC-05`: 直した場合は、`uv run --with pytest pytest` と `bun test adapters/opencode` がすべて通り、すべての `skills/*/SKILL.md` が 16,000 文字以下であることを確かめる。通った件数を残す。
- `AC-07`: 再評価をした場合は、Task 4 の `AC-07` と同じ確かめ方を再評価の依頼の文面に対して行う。
- `AC-09`: 再評価をした場合は、Task 4 の `AC-09` と同じ確かめ方を新しい `interview-alignment-3c-after` と `interview-alignment-3c-after-new` に対して行う。
- `AC-11`: 再評価をした場合は、Task 4 の `AC-11` と同じ確かめ方を再評価の結果に対して行う。
- `AC-18`: `git diff --name-only BASE..HEAD` が `skills/sdd-design/` の下、`tests/`、`docs/evaluations/interview-alignment.md` に限られ、`git diff --name-only BASE..HEAD -- evals hooks scripts adapters skills/sdd-plan skills/sdd-execute docs/sdd` が空であることを確かめる。出力を残す。

## Task 6: Record the human checks, completion, and roadmap

**Spec and dependencies:** `docs/sdd/specs/2026-12-11-interview-closeout-design.md` の「評価」（悪化の疑いの判断、人の確認）、「完了の記録」「ロードマップの更新」「未決事項」。ロードマップは `docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md`。Spec 3 の `AC-10` は `docs/sdd/specs/2026-12-03-interview-alignment-design.md`、Spec 3a の `AC-10` は `docs/sdd/specs/2026-12-04-interview-followup-design.md`、Spec 3b の `AC-17` は `docs/sdd/specs/2026-12-08-interview-open-items-case-names-design.md` にある。Task 5 が完了していることが前提。

**Deliverable:** 実行する側が、最後の評価（Task 5 で再評価した場合はその結果、それ以外は Task 4 の結果）の記録を人に見せ、次の答えを `[CONTEXT]` で渡す。答えがない場合は何も書かず `NEEDS_CONTEXT` を返す。人の答えを推測して書かない。

- AI 採点ごとに、判定が根拠と一致するか（`agent-decisions-section`、`save-open-item-after-ask`、`reexplain-on-confusion` の各回を含む）。
- 悪化の疑いがある課題ごとに、受け入れるかと、受け入れる場合の理由。悪化の疑いがない場合は、その確認。
- 合格の条件を満たさなかった場合は、次にどの spec に進むか。

`docs/evaluations/interview-alignment.md` の「Spec 3c の評価」の節に「人の確認」の小節を足し、上の答えを人の答えのとおりに書く。続けて「完了の記録」の小節を足す。

- 合格の条件を満たした場合: Spec 3、3a、3b、3c を完了として記録する。Spec 3 の `AC-10`、Spec 3a の `AC-10`、Spec 3b の `AC-17` の「課題ごと 3/3」の条件を、Spec 3c の合格の条件で置き換えたことを、最後の評価のラベル、revision、課題ごとの合格回数とともに書く。人が悪化を受け入れなかった課題がある場合は、完了と書かず、その内容を報告して `NEEDS_CONTEXT` を返す。
- 満たさなかった場合: Spec 3c を未達として記録し、最後の評価の課題ごとの合格回数と、人が答えた次の spec を書く。

ロードマップの Markdown を、結果に合わせて次の箇所だけ変える。

- 満たした場合: Spec 3、3a、3b、3c の状態の行を完了にし、評価の記録へのリンクを置く。冒頭の「先行修正と Spec の分割」の状態の文を合わせる。「依存関係と設計順」の次の作業を Spec 4 の設計にする。
- 満たさなかった場合: Spec 3c の状態の行を「評価未達で終了」にし、評価の記録へのリンクを置く。冒頭の状態の文を合わせる。次の作業を人が答えた spec にする。

ロードマップの HTML は、本文を直してから最後に digest を直す（digest が最新になった HTML への本文の追加の編集は hook が拒否する）。`python3 scripts/html-docs check --paths docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.html` が `allow` を返してから、評価文書とロードマップの Markdown と HTML だけをコミットする。

### Verification

- `AC-13`: 評価文書に、悪化の疑いがある課題ごとの人の判断と、受け入れた悪化の承認と理由（または悪化の疑いがないことの確認）があり、`[CONTEXT]` の人の答えと一致することを確かめる。答えの文面を報告に引用する。人の答えにない判断が書かれていれば不合格とする。
- `AC-14`: AI 採点ごとに、人が根拠を読んで判定と一致するかを答えた結果が記録されていることを確かめる。人の答えにない判断が書かれていれば不合格とする。
- `AC-16`: 合格の条件を満たした場合は、「完了の記録」に Spec 3、3a、3b、3c の完了と、3つの「課題ごと 3/3」の条件を置き換えたことがあり、書かれた合格回数が最後の評価の `result.json`（差し替えを含む）から計算した値と一致することを使い捨てのスクリプトで確かめる。満たさなかった場合は、Spec 3c の未達と合格回数が書かれ、Spec 3、3a、3b を完了と書いていないことを確かめる。出力を残す。
- `AC-17`: `git diff BASE..HEAD -- docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md` の変更が上の箇所だけで、Spec 3c の項と依存関係の行（設計時に追加済み）が残り、Spec 3b の状態が Spec 3b の設計書と中止の判断を示していること、結果に応じた状態と次の作業が書かれていることを確かめる。`html-docs check` が `allow` を返すことを確かめる。出力を残す。
- `AC-18`: この plan の基点（Task 1 の開始時の `HEAD`）から `HEAD` までで、`git diff --name-only <基点>..HEAD -- hooks scripts adapters skills/sdd-plan skills/sdd-execute` が空であること、`evals/` の差分が `evals/reexplain-on-confusion/` だけであること、`docs/sdd/specs` の差分がロードマップの Markdown と HTML だけで、`docs/sdd/plans` に差分がないこと、各課題の `max_turns` が `65ef88a` と同じであることを確かめる。出力を残す。
- `AC-05`: `uv run --with pytest pytest` と `bun test adapters/opencode` がすべて通ることを確かめる。通った件数を残す。
