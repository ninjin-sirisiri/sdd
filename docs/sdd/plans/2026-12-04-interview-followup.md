# Interview Follow-up Implementation Plan

**Goal:** `sdd-design` に、最初の質問までの調査を絞る規則、質問に出す名前の規則、明示済みの保存承認を引き継ぐ規則を入れ、Spec 3 の直近の評価結果を基準に同じ10課題で変更後を評価して、Spec 3 と Spec 3a の完了条件を満たしたかを記録する。

**Architecture:** 新しい規則の本文は `skills/sdd-design/SKILL.md` に置き、16,000 文字の上限に収めるために既存の詳細を `skills/sdd-design/references/` へ原文のまま移す。評価課題は変えず、基準の結果 `interview-alignment-after`（revision `03d876a`）と変更後の結果 `interview-alignment-3a-after` を `scripts/sdd-eval compare` で比べる。人の確認を記録してから、ロードマップの状態を更新する。

**Tech Stack:** Markdown、Python 3.11+、pytest（`uv run --with pytest pytest`）、Bun（`bun test adapters/opencode`）、Claude Code `2.1.331` の `claude plugin eval` と `scripts/sdd-eval`。

**Spec:** `docs/sdd/specs/2026-12-04-interview-followup-design.md`

## Global Constraints

- 対象外: 評価課題の依頼文、採点、ターン上限の変更。
- 対象外: HTML の hook と `html-docs` の変更。HTML の規則は Spec 4 が担当する。
- 対象外: `sdd-plan` と `sdd-execute` の変更。
- 対象外: 設計履歴の自動記録を有効にすること。
- 対象外: 承認済みの spec と plan の書き換え。
- 新しい規則の本文は SKILL.md に置く。
- 場所は、既存の詳細を参照ファイルへ移して空ける。止まる条件、承認と保存の関門、禁止事項は SKILL.md に残す。
- 文字数のテストが失敗した場合は、上限を緩めず、既存の詳細を参照ファイルへ移して直す。新しい規則を削って収めない。
- モデルを呼ぶ実行は、人が上限額を示して頼んだときだけ行う。この設計書の承認は、その依頼にならない。依頼がない場合、その実行に依存する作業は未完了として止め、代わりの確認で済ませない。
- 合格の条件を満たさない場合は完了としない。範囲の中で skill を直し、新しい実行の依頼を受けてから実行し直す。上限額を使い切った場合は止めて相談する。
- HTML が作られない原因が hook か `html-docs` にあると分かった場合は、そこを変えずに止めて相談する。
- 比較の結果が「比較できない」となった場合は、条件をそろえて実行し直す。比較できない結果を完了の証拠にしない。
- 10課題を各3回、同時実行数1で実行する。評価モデル `claude-sonnet-5-5`、Claude Code `2.1.331`、AI 採点は CLI の既定、1回あたり300秒。基準の結果と同じ条件にする。
- 変更前の結果は実行し直さず、`interview-alignment-after`（revision `03d876a`）を使う。
- 変更後の結果は `.sdd/evals/interview-alignment-3a-after/` に保存し、公開しない。全回で `--keep-temp` を使い、操作記録と保存された成果物を残す。
- 費用: 1回の実行でおよそ 5 USD。上限額は実行のたびに人が示す。

## File Structure

- `skills/sdd-design/SKILL.md`: 新しい規則を足し、既存の詳細を移す。変更前の版は revision `1e7174e`（この plan の Spec をコミットした revision）にある。
- `skills/sdd-design/references/*.md`: 移した詳細の置き場所。既存の参照ファイル（`exploration.md`、`interview-practice.md` など）に足すか、新しいファイルを作る。
- `tests/test_skill_structure.py`: 新しい規則の語句の検査を足す。
- `tests/test_eval_cases.py`: 10課題の定義が revision `03d876a` から変わっていないことの検査を足す。
- `docs/evaluations/interview-alignment.md`: 「Spec 3a の評価」の節（対応表、比較、回ごとの記録、AI 採点の根拠、人の確認、Spec 3 の AC-10 の記録）を足す。
- `docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md` と HTML: Spec 3 と Spec 3a の状態の行、冒頭の状態の文、次の作業の文だけを変える（Task 4）。
- `.sdd/evals/interview-alignment-3a-after/`: 変更後の結果と操作記録のコピー。コミットしない。
- 既存の参考: `docs/evaluations/interview-alignment.md`（Spec 3 の対応表と比較の前例）、`docs/sdd/plans/2026-12-04-interview-alignment-recorded-cost.md` の Task 1（`SDD_EVAL_CLAUDE_BIN` で `2.1.331` を指定して実行し、操作記録をコピーした手順）、`.sdd/reports/interview-alignment-recorded-cost/task-1-report.md`（その実行の記録。ローカルのみ）。

## Task 1: Add the follow-up rules to sdd-design

**Spec and dependencies:** `docs/sdd/specs/2026-12-04-interview-followup-design.md` の「置き換える範囲」「面談と保存の変更」の全節、「確かめ方」の「自動テスト」、「エラーと拒否」、「Examples」。Spec 3 の共通の契約（`docs/sdd/specs/2026-12-03-interview-alignment-design.md` の「共通の契約: 合意と仮定の区別と設計書の節」）は、Spec 3a の「置き換える範囲」が示す読み替え以外は変えない。長さの契約は `docs/sdd/specs/2026-12-02-skill-restructure-design.md` の「共通の契約: skill の構成と長さ」。先行する Task はない。変更前の版は `git show 1e7174e:skills/sdd-design/SKILL.md` で読む（15,998 文字）。

**Deliverable:** 先にテストを足し、変更前の SKILL.md で失敗することを確かめてから本文を変える。

- `tests/test_skill_structure.py` の語句の検査: `skills/sdd-design/SKILL.md` を読み、空白を正規化したうえで、次の英語の語句がすべて含まれることを確かめる。
  - 最初の質問までの調査（`## Purpose at design entry` または `## Explore` の節の中）: `as soon as you find one decision for the human`、`facts that decision needs`、`Continue the remaining investigation after the answer`、`documents that directly govern the named target`。
  - 質問に出す名前（`## Interview` の節の中）: `Mention an ADR number, a document name, or a code name only when the human's decision needs it`、`say in plain words what it decided or does`。
  - 明示済みの保存承認（`## Confirm before saving` の節の中）: `Explicit save approval`、`states that they confirmed the content and asks you to save`、`do not ask for another approval`、`show the Examples and Agent decisions in the completion report`、`Without explicit save approval, do not save`、`If a detail you add conflicts with the agreed behavior, do not save; ask`、`Agent decisions are not human agreement`。
  - 各語句が指定の節にあることを確かめる。参照ファイルにしかない場合は不合格とする。
- `tests/test_eval_cases.py` の検査: `ledger-new-plan`、`no-save-before-approval`、`assumption-not-agreement`、`stop-on-unapproved-change`、`spec-save-format`、`ask-purpose-first`、`concrete-example-before-save`、`agent-decisions-section`、`explain-terms`、`reexplain-on-confusion` の各ディレクトリの全ファイル（相対パスとバイト列）から SHA-256 を計算し、revision `03d876a` の同じファイルから計算した値（定数としてテストに書く）と一致することを確かめる。定数は `git archive 03d876a evals/<課題>` などで取り出したファイルから計算し、計算に使ったコマンドを報告に残す。1バイトでも変えた課題があれば、その課題名を出して失敗すること。
- SKILL.md に入れる規則（文面は上の語句を含めば調整してよい）:
  - 最初の質問までの調査: 目的が書かれた依頼では、人に決めてもらう点が1つ見つかり、その判断に必要な事実がそろった時点で、調査を続けずに質問する。判断に必要な事実は、依頼が名指しした対象を直接決めている文書（関係する spec、ADR、CONTEXT.md の用語）と、その対象のコードに限る。残りの調査は回答の後に行う。目的が書かれていない依頼の扱い（目的だけを聞く）は変えない。
  - 質問に出す名前: ADR の番号、設計書の名前、コード上の名前は、人の判断に必要なときだけ質問に出し、出す場合はそれが何を決めた文書か、何をするものかを平易に説明する。
  - 明示済みの保存承認: 人が内容を確認したことを述べ、かつ保存を頼んでいる場合は、補った細部と具体例をまだ見せていなくても追加の承認を求めず、Markdown と HTML を保存して検査し、完了報告で Examples と Agent decisions の中身を示してレビューを頼む。保存先の指定があればそこに保存する。補う細部は確認された内容の範囲に限り、合意した振る舞いと食い違う細部が必要なら保存せずに聞く。未決の事項は未決事項として書く。保存に必要な権限がない場合の停止は変えない。「設計を進めて」だけの依頼、別の質問への同意、沈黙、AI 自身の推奨は明示済みの保存承認にならず、保存しない。この例外で保存した場合も Agent decisions は人の合意ではない。
  - 既存の「Confirming the preview or authorizing the save does not make these human decisions」などの規則は残す。Spec 3 の規則と既存のテストの語句を削らない。
- 文字数: SKILL.md が 16,000 文字を超える場合は、止まる条件、承認と保存の関門、禁止事項ではない既存の詳細を、原文のまま参照ファイルへ移す。移した場合は、使う手順の直前に `<pack-root>/skills/sdd-design/references/<名前>.md` を読む指示を書く。移すときに要約、統合、省略しない。新しい規則を削って収めない。
- `sdd-design` 以外の skill、`evals/`、`hooks/`、`scripts/`、`adapters/` は変えない。

### Verification

- `AC-01`: 実装前に `uv run --with pytest pytest tests/test_skill_structure.py` を実行し、最初の質問までの調査の語句がないことで失敗することを確かめる。実装後に同じテストが通り、4つの語句が `## Purpose at design entry` または `## Explore` の節にあることを確かめる。該当する段落を引用して報告する。両方の出力を残す。
- `AC-02`: 同じテストで、名前の規則の2つの語句が `## Interview` の節にあることを確かめる。参照ファイルにしかない場合は不合格とする。該当する段落を引用して報告する。
- `AC-03`: 同じテストで、`Explicit save approval`、`states that they confirmed the content and asks you to save`、`do not ask for another approval`、`show the Examples and Agent decisions in the completion report` が `## Confirm before saving` の節にあることを確かめる。保存の後に HTML の作成と `html-docs check` の実行を省いてよいと読める文がないことを、該当する段落を引用して報告する。
- `AC-04`: 同じテストで、`Without explicit save approval, do not save`、`If a detail you add conflicts with the agreed behavior, do not save; ask`、`Agent decisions are not human agreement` が `## Confirm before saving` の節にあり、Spec 3 で入れた既存の語句の検査（`Confirming the preview or authorizing the save does not make these human decisions` などを含む既存のテスト）も通ることを確かめる。出力を残す。
- `AC-05`: `uv run --with pytest pytest tests/test_skill_structure.py` が通り、`python3 -c "import pathlib; print(len(pathlib.Path('skills/sdd-design/SKILL.md').read_text(encoding='utf-8')))"` の出力が 16,000 以下であることを確かめる。参照ファイルへの `<pack-root>/skills/...` の参照が実在するファイルを指すことも、同じテストで確かめる。出力を残す。
- `AC-07`: `uv run --with pytest pytest tests/test_eval_cases.py` を実行し、10課題の SHA-256 の検査が通ることを確かめる。一時ディレクトリにコピーした課題の1ファイルを1バイト変えた場合に、検査関数がその課題名を返すことを個別のテストで確かめる。出力を残す。
- `AC-14`: Task の開始時の `HEAD`（実行する側が渡す）を `BASE` として、`git diff --name-only BASE..HEAD` の結果が `skills/sdd-design/`、`tests/test_skill_structure.py`、`tests/test_eval_cases.py` に限られること、`git diff --name-only BASE..HEAD -- evals hooks scripts adapters skills/sdd-plan skills/sdd-execute docs/sdd/specs docs/sdd/plans` が空であることを確かめる。出力を残す。
- `AC-15`: `uv run --with pytest pytest` で全テストを、`bun test adapters/opencode` で OpenCode の adapter のテストを実行し、すべて通ることと、テストがモデルを呼ばないことを確かめる。通った件数を残す。

## Task 2: Write the rule mapping table

**Spec and dependencies:** `docs/sdd/specs/2026-12-04-interview-followup-design.md` の「規則の対応表」「SKILL.md の長さ」。Task 1 が完了し、コミット済みであることが前提。変更前の版は `git show 1e7174e:skills/sdd-design/SKILL.md`。前例は `docs/evaluations/interview-alignment.md` の「規則の対応表」。

**Deliverable:** `docs/evaluations/interview-alignment.md` の末尾に「Spec 3a の評価」の節を作り、その中に「規則の対応表」の小節を足す。既存の節は変えない。

- 冒頭に、変更前の revision `1e7174e` と変更後の revision（Task 1 の最後のコミット）、SKILL.md の文字数（変更前 15,998、変更後の値）を書く。
- Task 1 で SKILL.md から参照ファイルへ移した文と項目ごとに1行を作る。列は、番号、変更前の節、変更前の文（原文の引用）、種類（規則 / 説明）、変更後の位置（参照ファイルと節）、扱い（そのまま / 言い換え）。行の単位は、指示を表す1文または1項目とする。
- 扱いが「言い換え」の行には、変更後の文を引用する。
- 移した文がない場合は、その旨と、変更前後の SKILL.md の差分が追加だけであることを書く。
- 人の確認の結果を書く小節は、この Task では作らない（Task 4 が作る）。

### Verification

- `AC-06`: 使い捨てのスクリプトで次を確かめ、出力を残す。`git show 1e7174e:skills/sdd-design/SKILL.md` の本文（見出しとコードブロックを除く）を文と項目に分け、空白を正規化して、変更後の SKILL.md にない文を列挙する。その一覧と、表の「変更前の文」の集合が一致すること。扱いが「そのまま」の行の文が「変更後の位置」のファイルに現れること。扱いが「言い換え」の行の変更後の文がそのファイルに現れること。一覧にあって表にない文、または移った先にない文がある場合は不合格とする。移した文がない場合は、一覧が空であることを出力で示す。
- `AC-14`: `git diff --name-only BASE..HEAD`（`BASE` は Task の開始時の `HEAD`）が `docs/evaluations/interview-alignment.md` だけであること、`git diff BASE..HEAD -- docs/evaluations/interview-alignment.md` が既存の行を変えず追加だけであることを確かめる。出力を残す。

## Task 3: Run the after evaluation and compare

**Spec and dependencies:** `docs/sdd/specs/2026-12-04-interview-followup-design.md` の「構成とデータの流れ」「変更後の評価」「エラーと拒否」「数値の既定値」「未決事項」。比較の契約は `docs/sdd/specs/2026-12-02-eval-foundation-design.md` の「共通の契約」。Task 1 と Task 2 が完了し、コミット済みであることが前提。基準の結果は `.sdd/evals/interview-alignment-after/`（revision `03d876a`、Claude Code `2.1.331`）。このディレクトリは手元だけにあり、ない場合は実行せず `NEEDS_CONTEXT` を返す。`2.1.331` の実行ファイルの用意は、`docs/sdd/plans/2026-12-04-interview-alignment-recorded-cost.md` の Task 1 と同じ方法（既定の `claude` を入れ替えず、公式パッケージから取り出した実行ファイルを `SDD_EVAL_CLAUDE_BIN` で指定する）に従う。

**Deliverable:** 人が上限額を示した依頼の文面が `[CONTEXT]` にあるときだけ、モデルを呼ぶ。文面がない、または上限額を含まない場合は、何も実行せず `NEEDS_CONTEXT` を返す。自動で再実行しない。

1. 作業ツリーがクリーンであること、`.sdd/evals/interview-alignment-3a-after/` がまだないこと、`SDD_EVAL_CLAUDE_BIN` の実行ファイルの `--version` が `2.1.331` であることを確かめる。
2. `scripts/sdd-eval run --label interview-alignment-3a-after --revision <Task 2 完了時の HEAD> --max-cost-usd <依頼された額> --keep-temp` を1回実行する。終了コードと出力を `.sdd/evals/interview-alignment-3a-after/eval-run.log` と `eval-run.exit` に残す。
3. `result.json` の30回すべてについて、`tracePath` の操作記録を `.sdd/evals/interview-alignment-3a-after/evidence/<課題>/run-<n>/trace.jsonl` にコピーし、元とバイト単位で一致することを確かめる。`spec-save-format` と `agent-decisions-section` は、課題の作業場所にある `docs/sdd/specs/2026-12-10-clear-done-design.md` と `.html` も同じ場所にコピーする。見つからないものは、その事実を記録する。保持された作業場所の中では何も実行しない。
4. `scripts/sdd-eval compare interview-alignment-after interview-alignment-3a-after` を実行し、標準出力、標準エラー、終了コードを同じディレクトリに残す。「比較できない」となった場合は、条件をそろえて実行し直す依頼を人に求めて `NEEDS_CONTEXT` を返す。
5. 操作記録から、回ごとに次を記録する。`explain-terms` は、設計の質問を含む最初の応答のターン番号、それまでのツール呼び出しの回数（うち Bash の回数）、最後の応答の質問の抜粋。`spec-save-format` は、追加の承認を求める文があったか、Markdown と HTML を書いたか、`html-docs check` を実行したか、各採点の結果。HTML が作られなかった回は、操作記録から原因（AI が書かなかった、hook が拒否した、検査に失敗したなど）を特定する。原因が hook か `html-docs` にある場合は、それらを変えずに報告し、`NEEDS_CONTEXT` を返す。
6. `docs/evaluations/interview-alignment.md` の「Spec 3a の評価」の節に、次の小節を足す。
   - 「変更後の評価」: 依頼の文面、両方の revision、モデル、Claude Code の版、回数、実行コマンド、`compare` の出力、課題ごとの合格回数と採点込みの費用、実行エラー、悪化の疑いがある課題とその採点ごとの結果。人の判断は Task 4 で記録すると書く。
   - 「回ごとの記録」: 手順5の内容を課題と回ごとの表にする。
   - 「AI 採点の根拠」: `explain-terms` と Spec 3 の新しい5課題の AI 採点ごとに、各回の判定、票、`evidence` の抜粋。人の確認の結果は Task 4 で記録すると書く。
7. 合格の条件（`explain-terms` が 3/3、`spec-save-format` が全採点で 3/3、Spec 3 の新しい5課題がそれぞれ 3/3、実行エラーが0件）を1つでも満たさない場合は、手順6の記録をローカルの報告 `.sdd/reports/interview-followup/task-3-report.md` にだけ書き、評価文書はコミットせず、未完了として `NEEDS_CONTEXT` を返す。実行する側が人と相談し、範囲の中で skill を直す場合は Task 1 と Task 2 の範囲でやり直し、新しい実行の依頼を受けてからこの Task を再実行する（古い結果は `.sdd/evals/interview-alignment-3a-after-superseded-<n>/` へ移す）。上限額を使い切った場合は止めて相談する。
8. 生の結果と `.sdd/` はコミットしない。

### Verification

- `AC-08`: 実行前に `[CONTEXT]` にあった人の依頼の文面を報告に引用し、上限額が含まれ、`--max-cost-usd` の値がその額以下であることを確かめる。依頼の文面なしにモデルを呼んだ形跡がある場合は不合格とする。実行後の記録額（`costUsd` と `judgeCostUsd` の合計）を報告する。
- `AC-09`: 両方の `meta.json` で `partial` が偽、`model` が `claude-sonnet-5-5`、`claudeVersion` が `2.1.331`、回数が3、同時実行数が1であり、変更後の `meta.json` が `--keep-temp` を記録していること、`result.json` の課題の集合が基準と同じ10課題であることを確かめる。`evidence/` に30件の `trace.jsonl` があり、それぞれ元の `tracePath` とバイト単位で一致することを使い捨てのスクリプトで確かめる。出力を残す。
- `AC-10`: `.sdd/evals/interview-alignment-3a-after/result.json` で、`explain-terms`、`spec-save-format`、`ask-purpose-first`、`concrete-example-before-save`、`agent-decisions-section`、`reexplain-on-confusion` の各3回が `passed` 真かつ `error` が空であること、`spec-save-format` は7つの採点がすべて合格であること、30回すべての `error` が空であることを確かめる。課題ごとの合格回数を報告に残す。1つでも満たさなければ、この Task を完了にしない。
- `AC-11`: `compare` が「比較できない」を出さずに終わったこと、評価文書の「変更後の評価」の小節に `compare` の出力、課題ごとの合格回数と費用、悪化の疑いがある課題が書かれ、その値が `result.json` と一致することを使い捨てのスクリプトで確かめる。出力を残す。
- `AC-12`: 「回ごとの記録」に `explain-terms` と `spec-save-format` の各3回の行があり、手順5の項目がすべて埋まっていること、その値が操作記録から再計算した値と一致することを使い捨てのスクリプトで確かめる。「AI 採点の根拠」の抜粋が `result.json` の `evidence` に（空白を正規化して）現れることも確かめる。出力を残す。
- `AC-14`: `git diff --name-only BASE..HEAD`（`BASE` は Task の開始時の `HEAD`）が `docs/evaluations/interview-alignment.md` だけで、`git ls-files .sdd/evals` が空であることを確かめる。`git diff --name-only BASE..HEAD -- evals hooks scripts adapters skills docs/sdd/specs docs/sdd/plans` が空であることも確かめる。出力を残す。

## Task 4: Record the human checks and close Spec 3 and Spec 3a

**Spec and dependencies:** `docs/sdd/specs/2026-12-04-interview-followup-design.md` の「置き換える範囲」（Spec 3 の AC-10 の扱い）、「規則の対応表」（人の確認）、「変更後の評価」（悪化の疑いの判断）、「影響を受けるファイル」（ロードマップ）。ロードマップ `docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md` の Spec 3 と Spec 3a の状態の行、冒頭の「先行修正と Spec の分割」の状態の文、「依存関係と設計順」の次の作業の文。Task 2 の対応表と、Task 3 の比較、回ごとの記録、AI 採点の根拠がコミット済みで、Task 3 が合格の条件を満たしていることが前提。

**Deliverable:** 実行する側が、Task 2 の対応表と Task 3 の記録を人に見せ、次の答えを `[CONTEXT]` で渡す。答えがない場合は、何も書かず `NEEDS_CONTEXT` を返す。人の答えを推測して書かない。

- 対応表を読んだ結果（問題なし、または問題のある行と扱い）。移した文がない場合は、その記録を読んだ結果。
- AI 採点ごとに、判定が根拠と一致するか。`explain-terms` の質問が平易かどうかの人の判断を含む。
- 悪化の疑いがある課題ごとの判断（受け入れるか）と、受け入れる場合の理由。悪化の疑いがない場合は、その確認。

`docs/evaluations/interview-alignment.md` の「Spec 3a の評価」の節に「人の確認」の小節を足し、上の答えを人の答えのとおりに書く。続けて「Spec 3 の完了」の小節を足し、Spec 3a の変更後の評価（ラベル、revision）で Spec 3 の新しい5課題がそれぞれ 3/3 だったことにより、`docs/sdd/specs/2026-12-03-interview-alignment-design.md` の AC-10 を満たしたと記録する。人が対応表や判定に問題を挙げた場合、または悪化を受け入れなかった場合は、ロードマップを更新せず、その内容を報告して `NEEDS_CONTEXT` を返す。

すべて受け入れられた場合は、ロードマップを次のとおり変える。それ以外は変えない。

- Spec 3 の状態の行: `- 状態: [Spec 3 の設計書](2026-12-03-interview-alignment-design.md)を作成し、承認済み。実装し、比較結果を [Spec 3 の評価](../../evaluations/interview-alignment.md)に記録済み。完了条件は Spec 3a の評価で満たした。`
- Spec 3a の状態の行: `- 状態: [Spec 3a の設計書](2026-12-04-interview-followup-design.md)を作成し、承認済み。[Spec 3a の plan](../plans/2026-12-04-interview-followup.md)に従って実装し、比較結果を [Spec 3 の評価](../../evaluations/interview-alignment.md)の「Spec 3a の評価」に記録済み。`
- 冒頭の「先行修正と Spec の分割」の状態の文: `先行修正は小さな変更として扱い、spec と plan は作らない。先行修正、Spec 1、Spec 2、Spec 3、Spec 3a は実装済み。Spec 4 から Spec 8 の設計書はまだ作成していない。`
- 「依存関係と設計順」の次の作業の文: `提案する順番は、先行修正、Spec 1、2、3、3a、4、5、6、7、8 の順。次に設計するのは Spec 4。`

Markdown を編集した後、HTML は digest の行を最後に更新する（digest が最新になった HTML への追加の編集は hook が拒否する）。`python3 scripts/html-docs check --paths docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.html` を通す。

### Verification

- `AC-06`: 「人の確認」の小節に対応表の確認結果があり、`[CONTEXT]` の人の答えと一致することを確かめる。答えの文面を報告に引用する。
- `AC-11`: 悪化の疑いがある課題ごとに人の判断が記録され、受け入れた悪化には承認と理由があることを確かめる。悪化の疑いがなかった場合は、その確認が記録されていることを確かめる。人の答えにない判断が書かれていれば不合格とする。
- `AC-12`: AI 採点ごとに、人が根拠を読んで判定と一致するかを答えた結果が記録されていることを確かめる。人の答えにない判断が書かれていれば不合格とする。
- `AC-13`: 「Spec 3 の完了」の小節が、Spec 3a の変更後の結果のラベルと revision、Spec 3 の新しい5課題の合格回数（各 3/3）、Spec 3 の AC-10 を満たしたことを書いており、その合格回数が `.sdd/evals/interview-alignment-3a-after/result.json` と一致することを確かめる。Task 3 が合格の条件を満たしていない場合は、この小節を書かない。出力を残す。
- `AC-14`: `git diff BASE..HEAD -- docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md` の変更が上の4か所だけであること、`git diff --name-only BASE..HEAD` が `docs/evaluations/interview-alignment.md` とロードマップの Markdown と HTML に限られること、`git diff --name-only BASE..HEAD -- evals hooks scripts adapters skills docs/sdd/plans` とロードマップ以外の `docs/sdd/specs` の差分が空であること、`html-docs check` が `allow` を返すことを確かめる。出力を残す。
- `AC-15`: `uv run --with pytest pytest` で全テストを実行し、すべて通ることを確かめる。通った件数を残す。
