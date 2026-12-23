# Interview Alignment Recorded-Cost Re-evaluation Plan

**Goal:** 修正済みの設計面談の規則を、合意した予算と同じ評価条件で確かめる。

**Architecture:** 既存の変更前結果と、固定した修正後のコミットを比較する。評価を1回実行して証拠を保存し、完了条件を満たした場合にだけ人の確認とロードマップ更新へ進む。

**Tech Stack:** Markdown、Python 3.11+、Claude Code、`scripts/sdd-eval`。

**Spec:** `docs/sdd/specs/2026-12-04-interview-alignment-recorded-cost-design.md`

## Global Constraints

- 課題、採点条件、合格条件は変えない。
- 次の実行には `--max-cost-usd 8` を指定する。記録済みの費用と 8 USD の合計が 30 USD を超える場合は開始しない。
- 人が実行前に上限額を明示して依頼する。この設計の承認は、実行の依頼を兼ねない。
- 自動で再実行しない。
- 途中打ち切り、未実行、実行エラーのある結果を完了の証拠にしない。
- 生の結果と操作記録は公開・コミットしない。
- 既存の承認済みの設計書と計画、その HTML は変更されていない。

## File Structure

- `.sdd/evals/`: 過去と今回の結果、保存された操作記録と設計書の確認用コピー。
- `docs/evaluations/interview-alignment.md`: 比較、採点の根拠、人の確認。
- `docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md` と隣の HTML: 完了時のみ状態を更新。

## Task 1: Run and record the authorized evaluation

**Spec and dependencies:** `docs/sdd/specs/2026-12-04-interview-alignment-recorded-cost-design.md` の「予算と実行の依頼」「比較と証拠の保存」。比較は `docs/sdd/specs/2026-12-02-eval-foundation-design.md` の「共通の契約」に従う。評価対象は `03d876a96968bb20aa692ef3240b2dc474ff37e5`、変更前は `0918ade01589a94e1b53a89886398cd58c5ab3e9`。既存の変更前結果と、旧版で `reexplain-on-confusion` が合格したことについての人の判断を引き継ぐ。

**Deliverable:** 上限 8 USD を明記した人の依頼を受けてから実行する。作業ツリーがクリーンで、10課題の定義が変更前結果と一致することを確かめる。4回分の `result.json` から `costUsd` と `judgeCostUsd` を回ごとに足し、8 USD を加えて 30 USD 以下か確認する。既定版を入れ替えず、別途用意した `2.1.331` の実行ファイルを `SDD_EVAL_CLAUDE_BIN` で指定する。前回の変更後結果を空いている `interview-alignment-after-superseded-<n>` に退避し、`scripts/sdd-eval run --label interview-alignment-after --revision 03d876a96968bb20aa692ef3240b2dc474ff37e5 --max-cost-usd 8 --keep-temp` を1回実行する。

`agent-decisions-section` と `spec-save-format` の各回について、`tracePath` の操作記録と、課題の作業場所にある指定の Markdown・HTML を確認する。残っているファイルのコピーは `.sdd/evals/` に置き、残っていないものを報告する。採点で不合格になった回と、実行できなかった回は区別する。比較が成立し新規5課題が各 3/3 なら、結果・費用・AI 採点の根拠を評価文書に残す。いずれかの条件を満たさなければ、比較の可否、結果、根拠をローカルの報告に残して未完了で止める。

### Verification

- `AC-01`: 実行前の依頼を引用し、過去4回の採点込みの記録額、今回の指定額 8 USD、開始前の合計を示す。30 USD を超える、または依頼がなければ実行しない。実行後はコマンド、各実行の指定額と記録額、中断分を含む記録額の合計を残す。
- `AC-02`: 使用する実行ファイルの `--version` が `2.1.331` で、両結果の `meta.json` と `result.json` のモデル・版・10課題・各3回が一致することを確認する。変更後に `partial`、未実行、実行エラーがなく、新規5課題が各 3/3 の場合のみ完了できる。課題ごとの結果と比較コマンドの終了コードを報告する。
- `AC-03`: 実行引数の `--keep-temp` と `--no-publish`、対象2課題の各3回の操作記録・Markdown・HTML の有無を、結果ファイルと保存先を確認して記録する。見つからない証拠は明記する。`git ls-files .sdd/evals` が空で、既存の追跡済み `.sdd` の差分がないことを確認する。
- `AC-04`: `scripts/sdd-eval compare interview-alignment-before interview-alignment-after` の出力を保存し、課題ごとの合格回数と採点込みの費用を JSON と照合する。比較が成立し新規5課題が条件を満たした場合は、各3回の AI 判定と引用が `evidence` と一致することを確認し、人の確認を Task 2 に残す。未達時はローカルの報告で未完了と分かるようにする。
- `AC-05`: Task の開始時点から `docs/sdd/specs`、`docs/sdd/plans`、`evals` のコミット差分がないことを確認して出力を残す。今回コミットする場合は評価文書だけとする。

## Task 2: Record human review and close Spec 3

**Spec and dependencies:** 今回の設計の「比較と証拠の保存」、`docs/sdd/plans/2026-12-03-interview-alignment.md` の Task 6。Task 1 が完了し、比較と採点根拠がそろっていることが前提。

**Deliverable:** 対応表、比較の要約、新規5課題ごとの判定と根拠、悪化の疑いを人に示し、その確認結果を評価文書に記録する。悪化を受け入れるときは理由も記録する。未確認や受け入れられない点があればロードマップを更新しない。すべての条件が満たされたら、ロードマップの冒頭の進捗、Spec 3 の状態、次の作業の文だけを更新し、次は Spec 4 の設計とする。Markdown を先に編集し、別の操作で HTML を同期する。

### Verification

- `AC-04`: 人の回答の文面と、対応表・各課題の根拠・悪化の疑いの確認結果を評価文書で照合する。悪化の疑いがない場合はその旨を記録する。更新した場合はロードマップの変更が指定の3箇所に限られることを確認し、`python3 scripts/html-docs check --paths` にロードマップの Markdown と HTML を渡して `allow` を確認する。
- `AC-05`: Task のコミット範囲を `git diff --name-only` で確認し、評価文書とロードマップの組以外は変更されていないことを確認する。既存の承認済み設計書と計画、およびその HTML の差分が空であることを報告する。
