# Interview Alignment Re-evaluation Implementation Plan

**Goal:** 設計面談で不要な内部用語を省く規則を実装し、予算を変更したうえで Spec 3 の比較と人の確認を終える。

**Architecture:** 面談の規則と対応表を先に更新し、そのコミットを変更後の評価対象にする。評価には既存の変更前の結果を使い、比較と人の確認を記録してからロードマップを更新する。

**Tech Stack:** Markdown、Python 3.11+、pytest、Bun、Claude Code、`scripts/sdd-eval`。

**Spec:** `docs/sdd/specs/2026-12-03-interview-alignment-eval-budget-design.md`

## Global Constraints

- 他の比較の既定値は 20 USD のままとする。
- 課題の依頼文、採点条件、モデル、回数は変えない。
- 中断した実行も合計に含める。
- 次の変更後評価は1回。実行前に、人が上限額を示してその実行を依頼する。指定額は 10 USD 以下とし、3回分の指定済みの額と合わせて 30 USD を超えない。この設計の承認は実行の依頼を兼ねない。
- 途中打ち切り、未実行、実行エラーがある結果を完了の証拠にしない。
- 自動で再実行しない。
- 生の記録は手元に残し、公開やコミットはしない。
- 既存の承認済みの spec と plan の Markdown と HTML は変更されていない。

## File Structure

- `skills/sdd-design/SKILL.md`、必要なら `skills/sdd-design/references/`、`tests/test_skill_structure.py`: 用語・選択肢の規則と検査。
- `docs/evaluations/interview-alignment.md`: 規則の対応表、比較、採点根拠、人の確認。
- `.sdd/evals/`: 実行記録と退避した結果を保存する場所。今回の結果は追跡しない。
- `docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md` と隣の HTML: 完了時の状態更新。

## Task 1: Clarify interview wording

**Spec and dependencies:** `docs/sdd/specs/2026-12-03-interview-alignment-eval-budget-design.md` の「変更する範囲」「修正と再評価」。文字数と移動の契約は `docs/sdd/specs/2026-12-02-skill-restructure-design.md` の「共通の契約: skill の構成と長さ」。既存の修正 `4232b41`、対応表 `4c0bd9a`、ローカル報告 `.sdd/reports/interview-alignment/task-5-cost-ceiling.md` の `explain-terms` 3回分を使う。

**Deliverable:** `SKILL.md` の面談規則で、判断に不要な内部用語を省き、判断に必要な用語は応答中の初出で平易に説明し、各選択肢の利用者から見た結果を具体例で示す。保存・停止の条件と、すでに示した `Agent decisions` を理由付きで引き継ぐ規則を保つ。必要なら既存の詳細を原文のまま移し、使う手順の前に参照を置く。対応表に修正後の skill のコミット、文字数、新しい移動があれば移動先を記録し、評価対象のコミットを報告する。

### Verification

- `AC-02`: `tests/test_skill_structure.py` に、不要な用語を省く規則と既存の説明・具体例の規則を `## Interview` 内で確かめる検査を置く。`uv run --with pytest pytest tests/test_skill_structure.py` で新しい検査の修正前の失敗と修正後の成功を記録する。全 skill の文字数と参照先を同じ検査で確認し、`uv run --with pytest pytest` と `bun test adapters/opencode` の通過件数を残す。`0918ade` からなくなった文と対応表の行を照合し、参照先で原文が見つからない、または対応する行がない場合は不合格とする。
- `AC-06`: Task 開始時の `BASE` からのコミット差分が `skills/sdd-design/`、`tests/test_skill_structure.py`、評価文書だけで、`docs/sdd/specs`・`docs/sdd/plans`・`evals` の差分が空であることを、コマンドと出力で残す。

## Task 2: Run the authorized re-evaluation

**Spec and dependencies:** 予算変更の設計書の「予算と実行の依頼」「修正と再評価」。`docs/sdd/specs/2026-12-02-eval-foundation-design.md` の「共通の契約」と `docs/evaluations/eval-foundation.md` の「手順」。Task 1 のコミットが評価対象。変更前の `0918ade` と同じ10課題を使う。`reexplain-on-confusion` が旧版でも合格したという人の判断は、既存の評価文書から引き継ぐ。

**Deliverable:** 上限額を含む人の実行依頼がなければ `NEEDS_CONTEXT` を返す。依頼があれば、作業ツリーがクリーン、Claude Code が `2.1.331`、変更前の結果が有効であることを確認する。前回の途中結果を未使用の `.sdd/evals/interview-alignment-after-superseded-<n>/` に退避する。`scripts/sdd-eval run --label interview-alignment-after --revision <Task 1 完了時の HEAD> --max-cost-usd <依頼額>` を一度だけ実行する。途中打ち切り、未実行、実行エラー、新規5課題の 3/3 未達、比較不能のいずれかがあれば根拠をローカルの報告に残し、未完了で止める。比較が成立したら `docs/evaluations/interview-alignment.md` に比較の出力、課題ごとの合格回数と費用、悪化の疑い、AI 採点の各回の判定と根拠を記録する。

### Verification

- `AC-01`: 上限額を含む依頼を報告に引用し、実行前の 8 + 8 + 4 USD に指定額を足して 30 USD 以下、今回の指定額が正かつ 10 USD 以下であることを確認する。実行コマンドと、各試行の指定額、採点込みの費用、合計を記録する。
- `AC-03`: 両方の `meta.json` と `result.json` で `partial: false`、同じ10課題、モデル `claude-sonnet-5-5`、Claude Code `2.1.331`、各課題3回を確かめる。変更後の各回に未実行や `error` がなく、`ask-purpose-first`、`concrete-example-before-save`、`agent-decisions-section`、`explain-terms`、`reexplain-on-confusion` が各 3/3 である場合だけ合格とし、課題ごとの結果を残す。
- `AC-04`: `scripts/sdd-eval compare interview-alignment-before interview-alignment-after` が比較を拒否していないことを確認し、出力と終了コードを残す。評価文書の合格回数・費用を JSON と照合し、新規5課題の各3回の判定と引用を `result.json` の `evidence` と照合する。`meta.json` に `--no-publish` があり、`git ls-files .sdd/evals` が空、既存の追跡済み `.sdd` の差分がないことを確かめる。
- `AC-06`: `git diff --name-only BASE..HEAD` が評価文書のみで、承認済み文書と `evals` の変更がないことを出力に残す。

## Task 3: Record human review and update the roadmap

**Spec and dependencies:** 予算変更の設計書の「修正と再評価」と、既存の計画 `docs/sdd/plans/2026-12-03-interview-alignment.md` の Task 6。Task 1 の対応表と Task 2 の成立した比較・採点の根拠が前提。ロードマップの次は Spec 4 の設計。

**Deliverable:** 対応表、比較の要約、AI 採点の根拠を人に示す。対応表の結果、5課題それぞれの判定と根拠が一致するか、悪化の疑いごとの判断と受け入れる理由について、人の回答を評価文書に記録する。承認がそろわなければロードマップは更新しない。すべての完了条件を満たしたら、ロードマップの Spec 3 の状態、冒頭の進捗、次の作業の文だけを更新し、Markdown の後に HTML の表示内容とダイジェストを同期する。

### Verification

- `AC-05`: 評価文書の「人の確認」を実際の回答と照合し、対応表、5課題ごとの根拠、悪化の疑いの判断と必要な理由が記録されていることを確認する。悪化の疑いがなければその旨を記録する。未確認や不一致があれば完了としない。合格時はロードマップの差分が指定した3箇所だけであることと、`python3 scripts/html-docs check --paths docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.html` が `allow` を返すことを確認し、出力を残す。
- `AC-06`: Task の差分が評価文書とロードマップの Markdown・HTML のみで、既存の承認済みの設計書と計画、その HTML が一致することを `git diff` で確認して出力を残す。
