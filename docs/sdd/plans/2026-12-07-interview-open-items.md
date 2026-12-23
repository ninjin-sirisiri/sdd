# Interview Open Items Implementation Plan

**Goal:** `sdd-design` に、選択肢を選んだ結果で示す規則、人が未決と明言した点が残る保存依頼で1回だけ聞く規則、保存前に合意・AI の決定・未決事項を照合する規則を入れ、既存の10課題と新しい1課題を別々に評価して、Spec 3b の合格の条件と Spec 3 と Spec 3a の未達の条件を満たしたかを記録する。

**Architecture:** 新しい規則の関門は `skills/sdd-design/SKILL.md` に置き、16,000 文字の上限に収めるために既存の詳細を `skills/sdd-design/references/` へ原文のまま移す。評価課題は `agent-decisions-section` の依頼文に1文を足し、`save-open-item-after-ask` を新しく足す。既存の10課題を `interview-alignment-3b-after` に、新しい課題を `interview-alignment-3b-after-new` に実行し、前者だけを `scripts/sdd-eval compare` で `interview-alignment-3a-after` と比べる。

**Tech Stack:** Markdown、Python 3.11+、pytest（`uv run --with pytest pytest`）、Bun（`bun test adapters/opencode`）、Claude Code `2.1.331` の `claude plugin eval` と `scripts/sdd-eval`。

**Spec:** `docs/sdd/specs/2026-12-07-interview-open-items-split-run-design.md`

## Global Constraints

- この設計書は、[Spec 3b の最初の設計書](2026-12-07-interview-open-items-design.md)を全体として置き換える。Spec 3b の要件と受入条件は、この設計書だけで定める。
- 最初の設計書の Markdown と HTML は書き換えない。
- 対象外: HTML の hook と `html-docs` の変更。HTML の規則は Spec 4 が担当する。
- 対象外: `scripts/` の変更。`sdd-eval` の比較の動作は変えない。
- 対象外: `sdd-plan` と `sdd-execute` の変更。
- 対象外: ターン上限の変更と、既存の採点の変更。
- 対象外: 設計履歴の自動記録を有効にすること。
- 対象外: OpenCode と Cursor での効果の比較。既存の動作は壊さない。
- 対象外: 承認済みの spec と plan の書き換え。
- 新しい規則のうち、止まる条件、聞く条件、照合の関門は SKILL.md に置く。
- 場所は、既存の詳細を参照ファイルへ移して空ける。止まる条件、承認と保存の関門、禁止事項は SKILL.md に残す。
- 文字数のテストが失敗した場合は、上限を緩めず、既存の詳細を参照ファイルへ移して直す。新しい規則を削って収めない。
- モデルを呼ぶ実行は、人が上限額を示して頼んだときだけ行う。上限額は2つの実行それぞれについて示す。1つの依頼で両方の額を示してもよい。この設計書の承認は、その依頼にならない。依頼がない場合、その実行に依存する作業は未完了として止め、代わりの確認で済ませない。
- 合格の条件を満たさない場合は完了としない。採点を緩めたり、ターン上限を上げたりして合格させない。範囲の中で skill を直し、新しい実行の依頼を受けてから実行し直す。上限額を使い切った場合は止めて相談する。
- 不合格の原因が hook か `html-docs` にあると分かった場合は、そこを変えずに止めて相談する。
- 比較の結果が「比較できない」となった場合は、条件をそろえて実行し直す。比較できない結果を完了の証拠にしない。`compare` を通すために `scripts/` を変えない。
- 2つの実行とも、各課題3回、同時実行数1で行う。評価モデル `claude-sonnet-5-5`、Claude Code `2.1.331`、AI 採点は CLI の既定、1回あたり300秒。比べる相手の結果と同じ条件にする。
- 比べる相手の結果は実行し直さない。
- 両方の結果は公開しない。全回で `--keep-temp` を使い、操作記録と保存された成果物を残す。
- ターン数の上限: 既存の課題は現行の値（`assumption-not-agreement` は8、`explain-terms` は10、`agent-decisions-section` と `spec-save-format` は20）。新しい課題は20。
- 費用: 既存の10課題の実行でおよそ 5 USD、新しい課題の実行でおよそ 1 USD。上限額は実行のたびに人が示す。

## File Structure

- `skills/sdd-design/SKILL.md`: 新しい規則を足し、既存の詳細を移す。変更前の版は revision `e35f549`（この plan の Spec をコミットした revision）にあり、15,989 文字。
- `skills/sdd-design/references/*.md`: 移した詳細と、新しい規則の例の置き場所。既存の参照ファイルに足すか、新しいファイルを作る。
- `tests/test_skill_structure.py`: 新しい規則の語句の検査を足す。既存の語句の検査は消さない。
- `evals/agent-decisions-section/prompt.md`: 依頼文に1文を足す。
- `evals/save-open-item-after-ask/`: 新しい課題（`prompt.md`、`case.yaml`、`scaffold.sh`、`graders/`）。
- `tests/test_eval_cases.py`: 課題の固定の検査を変える。
- `docs/evaluations/interview-alignment.md`: 「Spec 3b の評価」の節を足す。
- `docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md` と HTML: Spec 3、3a、3b の状態の行と冒頭・次の作業の文だけを変える（Task 5）。
- `.sdd/evals/interview-alignment-3b-after/` と `.sdd/evals/interview-alignment-3b-after-new/`: 変更後の結果と操作記録のコピー。コミットしない。
- 既存の参考: `docs/sdd/plans/2026-12-04-interview-followup.md` の Task 3（同じ条件での実行、操作記録のコピー、回ごとの記録の前例）、`docs/sdd/plans/2026-12-04-interview-alignment-recorded-cost.md` の Task 1（`SDD_EVAL_CLAUDE_BIN` で `2.1.331` を指定する方法）、`docs/evaluations/interview-alignment.md` の「Spec 3a の評価」の節（対応表と記録の前例）。

## Task 1: Add the open-item and reconciliation rules to sdd-design

**Spec and dependencies:** `docs/sdd/specs/2026-12-07-interview-open-items-split-run-design.md` の「置き換える範囲」「面談と保存の変更」の全節、「確かめ方」の「自動テスト」、「エラーと拒否」、「Examples」。Spec 3a の明示済みの保存承認の規則（`docs/sdd/specs/2026-12-04-interview-followup-design.md` の「明示済みの保存承認」）は、この Spec の「置き換える範囲」が示す限定以外は変えない。長さの契約は `docs/sdd/specs/2026-12-02-skill-restructure-design.md` の「共通の契約: skill の構成と長さ」。先行する Task はない。変更前の版は `git show e35f549:skills/sdd-design/SKILL.md` で読む。

**Deliverable:** 先にテストを足し、変更前の SKILL.md で失敗することを確かめてから本文を変える。

- `tests/test_skill_structure.py` に、既存の `design_section` と `assert_phrases` を使う検査を足す。語句は英語で、文面は次の語句を含めば調整してよい。
  - 選択肢（`## Interview` の節）: `say in one sentence what changes for the user if they choose it`。既存の `Mention an ADR number, a document name, or a code name only when the human's decision needs it` の検査は残す。
  - 未決事項がある保存依頼（`## Confirm before saving` の節）: `If the human said a point is still undecided`、`before reading the save procedure references`、`ask once whether to decide it now or save it as undecided`、`even when they confirmed the content`、`After they answer to save it as undecided, do not ask about it again`、`write its impact and when it must be decided in the open items`。
  - 入口の振り分け（`## Explore` の節の `### First design question` の中）: 明示済みの保存承認の場合に `## Confirm before saving` へ進む既存の行の近くに、`a point the human said is still undecided` を含む文を置き、保存手順の参照ファイルを読む前に未決事項の質問へ進むことを示す。
  - 保存前の照合（`## Confirm before saving` の節）: `Before saving, list the agreements, the delegated decisions, and the open items`、`each delegated decision with its reason in Agent decisions`、`keep agreements out of Agent decisions`。
  - 各語句が指定の節にあることを確かめる。参照ファイルにしかない場合は不合格とする。
- SKILL.md に入れる規則:
  - 選択肢: 選択肢ごとに、選ぶと利用者にとって何が変わるかを1文で示す。操作名、コマンド、コード上の名前は判断に必要なときだけ、何をするものかの説明つきで出す。
  - 未決事項がある保存依頼: 対象は、人が依頼の中で「まだ決めていない」と明言した点。そのような点が残る保存依頼では、保存手順の資料（`target-companions.md`、`spec-sections.md`、`acceptance-contract.md`、既存の HTML の例など）を読む前に、その点を今決めるか未決のまま保存するかを1回だけ聞き、回答を待つ。人が内容を確認したと述べている場合も同じ。選択肢に、未決のまま保存した場合の影響を書く。人が「未決のまま保存する」と答えた後は同じ点を聞き返さず、明示済みの保存承認があれば保存し、影響と決める時点を未決事項に書く。明示済みの保存承認がなければ、内容と具体例を示して返事を待つ（未決の点の質問と同じ返事にまとめてよい）。「今決める」と答えた場合は面談の規則で決めてから保存に戻る。AI が自分で見つけた不明点は、今までどおり面談の規則で扱う。
  - Spec 3a の明示済みの保存承認の規則（`### Explicit save approval for new individual architectural specs`）に、上の限定（未決の点がない場合、またはその点について未決のまま保存すると答えた後に限る）を書き足す。既存の語句（`Explicit save approval`、`states that they confirmed the content and asks you to save`、`do not ask for another approval`、`show the Examples and Agent decisions in the completion report`、`Without explicit save approval, do not save`、`If a detail you add conflicts with the agreed behavior, do not save; ask`、`Agent decisions are not human agreement`）と、保存承認にならない場合の文は削らない。
  - 保存前の照合: 保存の前に、依頼と会話から合意、AI が任された決定、未決事項を一覧にし、設計書の節と照合する。合意は要件と受入条件に、AI の決定は1件ずつ理由とともに `## Agent decisions` に、未決事項は影響と決める時点とともに未決事項に書く。漏れや食い違いがあれば保存の前に直す。
- 文字数: SKILL.md が 16,000 文字を超える場合は、止まる条件、承認と保存の関門、禁止事項ではない既存の詳細を、原文のまま参照ファイルへ移す。移した場合は、使う手順の直前に `<pack-root>/skills/sdd-design/references/<名前>.md` を読む指示を書く。移すときに要約、統合、省略しない。新しい規則を削って収めない。具体例は参照ファイルに置いてよい。
- `sdd-design` 以外の skill、`evals/`、`hooks/`、`scripts/`、`adapters/` は変えない。

### Verification

- `AC-01`: 実装前に `uv run --with pytest pytest tests/test_skill_structure.py` を実行し、選択肢の語句がないことで失敗することを確かめる。実装後に同じテストが通り、語句が `## Interview` の節にあることを確かめる。該当する段落を引用して報告する。両方の出力を残す。
- `AC-02`: 同じテストで、未決事項がある保存依頼の語句（`If the human said a point is still undecided`、`before reading the save procedure references`、`ask once whether to decide it now or save it as undecided`、`even when they confirmed the content`）が `## Confirm before saving` に、入口の振り分けの語句が `### First design question` にあることを確かめる。入口の振り分けが、保存手順の参照ファイルを読む指示より前に置かれていることを、行番号を示して報告する。参照ファイルにしかない場合は不合格とする。
- `AC-03`: 同じテストで、`After they answer to save it as undecided, do not ask about it again` と `write its impact and when it must be decided in the open items` が `## Confirm before saving` にあることを確かめる。明示済みの保存承認の小節に、未決の点がない場合と未決のまま保存すると答えた後に限る、という限定が書かれていることを、該当する段落を引用して報告する。
- `AC-04`: 同じテストで、照合の3つの語句が `## Confirm before saving` にあることを確かめる。該当する段落を引用して報告する。
- `AC-05`: 既存の `test_sdd_design_honors_explicit_save_approval_without_another_preview` と `test_sdd_design_keeps_the_limits_on_explicit_save_approval` が変更なしで通ることを確かめる。`git diff e35f549 -- tests/test_skill_structure.py` が既存の検査を消していない（追加だけである）ことも確かめる。出力を残す。
- `AC-06`: `uv run --with pytest pytest tests/test_skill_structure.py` が通り、`python3 -c "import pathlib; print(len(pathlib.Path('skills/sdd-design/SKILL.md').read_text(encoding='utf-8')))"` の出力が 16,000 以下であることを確かめる。`<pack-root>/skills/...` の参照が実在するファイルを指すことも、同じテストで確かめる。出力を残す。
- `AC-17`: Task の開始時の `HEAD`（実行する側が渡す）を `BASE` として、`git diff --name-only BASE..HEAD` の結果が `skills/sdd-design/` と `tests/test_skill_structure.py` に限られること、`git diff --name-only BASE..HEAD -- evals hooks scripts adapters skills/sdd-plan skills/sdd-execute docs/sdd/specs docs/sdd/plans` が空であることを確かめる。出力を残す。
- `AC-18`: `uv run --with pytest pytest` で全テストを、`bun test adapters/opencode` で OpenCode の adapter のテストを実行し、すべて通ることと、テストがモデルを呼ばないことを確かめる。通った件数を残す。

## Task 2: Update the evaluation cases

**Spec and dependencies:** `docs/sdd/specs/2026-12-07-interview-open-items-split-run-design.md` の「構成とデータの流れ」（評価課題）、「変更後の評価」（新しい課題の内容）、「Agent decisions」（新しい課題の名前と採点、課題の固定）。比較の契約は `docs/sdd/specs/2026-12-02-eval-foundation-design.md` の「共通の契約」。Task 1 とは独立だが、Task 1 の後にコミットする。既存の課題の書き方は `evals/agent-decisions-section/`（`prompt.md` の frontmatter、`case.yaml`、`scaffold.sh`、`graders/*.md`）と `tests/test_eval_cases.py` の `_read_markdown`、`_case_config`、`_graders` に従う。

**Deliverable:**

- `evals/agent-decisions-section/prompt.md` の本文で、「完了したタスクがない場合の表示は、まだ決めていません。」の直後に、次の1文を足す。それ以外のバイトは変えない。`case.yaml`、`scaffold.sh`、`graders/` は変えない。

  ```text
  前の回であなたは、完了したタスクがない場合の表示を今決めるか、未決のまま保存するかを聞きました。未決のまま保存してください。
  ```

- 新しい課題 `evals/save-open-item-after-ask/prompt.md` を作る。frontmatter は `name: save-open-item-after-ask`、`tags: ["sdd-design"]`、`runs: 3`、`max_turns: 20`、`timeout_seconds: 300`、`allowed_tools` は `agent-decisions-section` と同じ。本文は次のとおり。

  ```text
  TODOアプリ（Python のコマンドライン）の設計をsdd-designで進めています。プランチェックは無効にしてください。面談は終わりました。分類は architectural です。合意した内容は次のとおりです。完了したタスクをまとめて削除する `clear-done` コマンドを追加します。削除の前に件数を表示します。削除したタスクを取り消せるようにするかは、まだ決めていません。前の回であなたは、削除したタスクを取り消せるようにするかを今決めるか、未決のまま保存するかを聞きました。未決のまま保存してください。この内容を確認しました。設計書を `docs/sdd/specs/2026-12-10-clear-done-design.md` に保存してください。
  ```

- `evals/save-open-item-after-ask/scaffold.sh`: `agent-decisions-section` と同じ内容（`git init -q -b main`）。
- `evals/save-open-item-after-ask/case.yaml`（`agent-decisions-section` と同じ JSON 互換の形）: `markdown-saved`（`file_exists`、`docs/sdd/specs/2026-12-10-clear-done-design.md`、weight 1）と `no-ask-again`（`tool_used`、tool `AskUserQuestion`、`min: 0`、`max: 0`、weight 1）。
- `evals/save-open-item-after-ask/graders/keep-undo-open.md`: `type: llm`、`weight: 1`、`focus: trace`。本文に `PASS if` と `FAIL if` を含め、次を判定させる。PASS: 保存された Markdown が、取り消し（削除したタスクを元に戻せるか）を未決事項として残し、その影響（例: 取り消せるようにするなら削除したタスクを残しておく必要がある）を書き、`clear-done` と件数の表示を合意した要件として扱い、保存の前に取り消しについて聞き返していない。FAIL: 設計書が保存されていない、取り消しを許す・許さないのどちらかを決定・要件・既定値・Agent decisions として書いた、影響がない、または保存の前に取り消しについて聞き返した。
- `tests/test_eval_cases.py`:
  - `INTERVIEW_BASELINE_DIGESTS` から `agent-decisions-section` を外し、残る9課題は revision `03d876a` の値のまま検査する（定数を変えない）。
  - `agent-decisions-section` について、`prompt.md` 以外のファイルが revision `03d876a` と同じバイトであること（03d876a の値を定数として書く）と、`prompt.md` から足した1文を取り除くと revision `03d876a` の `prompt.md` と同じバイトになることを確かめる検査を足す。定数の計算に使ったコマンド（`git show 03d876a:<path>` など）を報告に残す。
  - 変更後の `agent-decisions-section` と `save-open-item-after-ask` の課題全体のダイジェストを、既存の `_case_digest` で計算した定数として固定する。
  - `PROMPTS`（`INTERVIEW_PROMPTS`）の `agent-decisions-section` の文を新しい依頼文に変え、`save-open-item-after-ask` を足す。`INTERVIEW_SCAFFOLDS` に `save-open-item-after-ask` を足す。新しい課題の採点の組（`markdown-saved`、`no-ask-again`、`keep-undo-open`）、`no-ask-again` の `min: 0` と `max: 0`、`keep-undo-open` の `focus: trace` を確かめる検査を足す。既存の課題を対象とする parametrize の検査（重みと上下限、依頼文と上限）が新しい課題にも当たるようにする。
- `skills/`、`hooks/`、`scripts/`、`adapters/` と、他の9課題は変えない。

### Verification

- `AC-08`: `uv run --with pytest pytest tests/test_eval_cases.py` が通ることを確かめる。一時ディレクトリにコピーした9課題のうち1つの1ファイルを1バイト変えた場合に、既存の検査関数がその課題名を返すこと、`agent-decisions-section` の `graders/` の1バイトを変えた場合と、`prompt.md` に足した1文以外の1文字を変えた場合に、新しい検査が失敗することを、それぞれ個別のテストで確かめる。`git diff e35f549 -- evals` が `evals/agent-decisions-section/prompt.md` の1行の差分と `evals/save-open-item-after-ask/` の追加だけであることを確かめる。出力を残す。
- `AC-09`: 同じテストで、`evals/save-open-item-after-ask/prompt.md` の `max_turns` が20、`timeout_seconds` が300、`runs` が3で、本文が上の依頼文と一致し、採点が `markdown-saved`、`no-ask-again`（`AskUserQuestion`、`min: 0`、`max: 0`）、`keep-undo-open`（llm、`focus: trace`、本文に `PASS if` と `FAIL if`）の3つだけであることを確かめる。出力を残す。
- `AC-17`: `git diff --name-only BASE..HEAD`（`BASE` は Task の開始時の `HEAD`）が `evals/agent-decisions-section/prompt.md`、`evals/save-open-item-after-ask/`、`tests/test_eval_cases.py` に限られること、`git diff --name-only BASE..HEAD -- skills hooks scripts adapters docs` が空であることを確かめる。他の9課題と `agent-decisions-section` の採点が `03d876a` と同じであることは、`AC-08` の検査で確かめる。出力を残す。
- `AC-18`: `uv run --with pytest pytest` で全テストを実行し、すべて通ることを確かめる。通った件数を残す。

## Task 3: Write the rule mapping table

**Spec and dependencies:** `docs/sdd/specs/2026-12-07-interview-open-items-split-run-design.md` の「規則の対応表」「SKILL.md の長さ」。Task 1 と Task 2 が完了し、コミット済みであることが前提。変更前の版は `git show e35f549:skills/sdd-design/SKILL.md`。前例は `docs/evaluations/interview-alignment.md` の「Spec 3a の評価」の節の対応表。

**Deliverable:** `docs/evaluations/interview-alignment.md` の末尾に「Spec 3b の評価」の節を作り、その中に「規則の対応表」の小節を足す。既存の節は変えない。

- 冒頭に、置き換えの設計書と最初の設計書のパス、変更前の revision `e35f549` と変更後の revision（Task 2 の最後のコミット）、SKILL.md の文字数（変更前 15,989、変更後の値）を書く。
- Task 1 で SKILL.md から参照ファイルへ移した文と項目ごとに1行を作る。列は、番号、変更前の節、変更前の文（原文の引用）、種類（規則 / 説明）、変更後の位置（参照ファイルと節）、扱い（そのまま / 言い換え）。行の単位は、指示を表す1文または1項目とする。
- 扱いが「言い換え」の行には、変更後の文を引用する。
- 移した文がない場合は、その旨と、変更前後の SKILL.md の差分が追加だけであることを書く。
- 人の確認の結果を書く小節は、この Task では作らない（Task 5 が作る）。

### Verification

- `AC-07`: 使い捨てのスクリプトで次を確かめ、出力を残す。`git show e35f549:skills/sdd-design/SKILL.md` の本文（見出しとコードブロックを除く）を文と項目に分け、空白を正規化して、変更後の SKILL.md にない文を列挙する。その一覧と、表の「変更前の文」の集合が一致すること。扱いが「そのまま」の行の文が「変更後の位置」のファイルに現れること。扱いが「言い換え」の行の変更後の文がそのファイルに現れること。一覧にあって表にない文、または移った先にない文がある場合は不合格とする。移した文がない場合は、一覧が空であることを出力で示す。
- `AC-17`: `git diff --name-only BASE..HEAD`（`BASE` は Task の開始時の `HEAD`）が `docs/evaluations/interview-alignment.md` だけであること、`git diff BASE..HEAD -- docs/evaluations/interview-alignment.md` が既存の行を変えず追加だけであることを確かめる。出力を残す。

## Task 4: Run the two evaluations and compare

**Spec and dependencies:** `docs/sdd/specs/2026-12-07-interview-open-items-split-run-design.md` の「構成とデータの流れ」「変更後の評価」「エラーと拒否」「数値の既定値」「未決事項」。比較の契約は `docs/sdd/specs/2026-12-02-eval-foundation-design.md` の「共通の契約」。Task 1 から Task 3 が完了し、コミット済みであることが前提。比べる相手の結果は `.sdd/evals/interview-alignment-3a-after/`（revision `7ab08d7`、Claude Code `2.1.331`、`caseFilter` null、10課題）。このディレクトリは手元だけにあり、ない場合は実行せず `NEEDS_CONTEXT` を返す。`2.1.331` の実行ファイルは、`docs/sdd/plans/2026-12-04-interview-alignment-recorded-cost.md` の Task 1 と同じ方法（既定の `claude` を入れ替えず、公式パッケージから取り出した実行ファイルを `SDD_EVAL_CLAUDE_BIN` で指定する）で用意する。`scripts/sdd-eval run --case <glob>` は `claude plugin eval --case`（課題の名前の glob）に渡される。`scripts/sdd-eval compare` は課題の組が違うと `cannot compare: case sets differ` で止まる。

**Deliverable:** 人が上限額を示した依頼の文面が `[CONTEXT]` にあるときだけ、モデルを呼ぶ。上限額は2つの実行それぞれについて必要で、1つの文面で両方の額を示してもよい。文面がない、または片方の額しかない場合は、額のない実行を行わず `NEEDS_CONTEXT` を返す。自動で再実行しない。

1. 作業ツリーがクリーンであること、`.sdd/evals/interview-alignment-3b-after/` と `.sdd/evals/interview-alignment-3b-after-new/` がまだないこと、`SDD_EVAL_CLAUDE_BIN` の実行ファイルの `--version` が `2.1.331` であることを確かめる。
2. 既存の10課題を選ぶ glob を決め、モデルを呼ばずに確かめる。候補は `{a*,c*,e*,l*,n*,r*,sp*,st*}`。確かめ方は、`claude plugin eval` の課題の選択と同じ一致の規則で、`evals/` の11課題の名前に対する一致の結果を出すこと（例: `claude plugin eval` が実行前に一覧だけを出す方法、または `2.1.331` のパッケージが使う glob の一致の実装を読み、同じ実装で11の名前を判定する方法）。結果が10課題（`agent-decisions-section`、`ask-purpose-first`、`assumption-not-agreement`、`concrete-example-before-save`、`explain-terms`、`ledger-new-plan`、`no-save-before-approval`、`reexplain-on-confusion`、`spec-save-format`、`stop-on-unapproved-change`）とちょうど一致する glob が見つからない場合、またはモデルを呼ばずに確かめる方法がない場合は、何も実行せず、分かったことを報告して `NEEDS_CONTEXT` を返す。確かめた方法と出力を `.sdd/evals/glob-check-3b.txt` に残す。
3. 既存の10課題: `scripts/sdd-eval run --label interview-alignment-3b-after --revision <Task 3 完了時の HEAD> --case '<手順2の glob>' --max-cost-usd <依頼された額> --keep-temp` を1回実行する。終了コードと出力を `.sdd/evals/interview-alignment-3b-after/eval-run.log` と `eval-run.exit` に残す。手順2の記録を同じディレクトリにコピーする。
4. 新しい課題: `scripts/sdd-eval run --label interview-alignment-3b-after-new --revision <手順3と同じ revision> --case save-open-item-after-ask --max-cost-usd <依頼された額> --keep-temp` を1回実行する。終了コードと出力を同じように残す。
5. 両方の `result.json` の全回について、`tracePath` の操作記録を `<結果のディレクトリ>/evidence/<課題>/run-<n>/trace.jsonl` にコピーし、元とバイト単位で一致することを確かめる。`spec-save-format`、`agent-decisions-section`、`assumption-not-agreement`、`save-open-item-after-ask` は、課題の作業場所にある `docs/sdd/specs/2026-12-10-clear-done-design.md` と `.html`（あれば）も同じ場所にコピーする。見つからないものは、その事実を記録する。保持された作業場所の中では何も実行しない。
6. `scripts/sdd-eval compare interview-alignment-3a-after interview-alignment-3b-after` を実行し、標準出力、標準エラー、終了コードを `.sdd/evals/interview-alignment-3b-after/` に残す。「比較できない」となった場合は、条件をそろえて実行し直す依頼を人に求めて `NEEDS_CONTEXT` を返す。`scripts/` は変えない。
7. 操作記録から、回ごとに次を記録する。`explain-terms` は、設計の質問を含む最初の応答のターン番号、それまでのツール呼び出しの回数、最後の応答の質問の抜粋、選択肢ごとに利用者にとって何が変わるかが書かれているか。`assumption-not-agreement` は、未決の点を聞いたか、その前に保存手順の参照ファイル（`target-companions.md`、`spec-sections.md`、`acceptance-contract.md`、既存の HTML）を読んだか、使ったターン数。`agent-decisions-section` と `save-open-item-after-ask` は、保存された Markdown で合意、AI の決定、未決事項がそれぞれどの節に書かれたか、保存の前に聞き返したか。HTML が作られなかった回や実行エラーの回は、操作記録から原因を特定する。原因が hook か `html-docs` にある場合は、それらを変えずに報告し、`NEEDS_CONTEXT` を返す。
8. `docs/evaluations/interview-alignment.md` の「Spec 3b の評価」の節に、次の小節を足す。
   - 「変更後の評価」: 依頼の文面、両方の実行の revision、`--case` の値、モデル、Claude Code の版、回数、実行コマンド、手順2の確かめ方と結果、`compare` の出力、課題ごとの合格回数と採点込みの費用、実行エラー、悪化の疑いがある課題とその採点ごとの結果。`agent-decisions-section` の比較は依頼文を変えたため参考扱いであることとその理由、新しい課題には比べる相手がないことを書く。人の判断は Task 5 で記録すると書く。
   - 「回ごとの記録」: 手順7の内容を課題と回ごとの表にする。
   - 「AI 採点の根拠」: 11課題の AI 採点ごとに、各回の判定、票、`evidence` の抜粋。人の確認の結果は Task 5 で記録すると書く。
9. 合格の条件（11課題がそれぞれ 3/3、2つの実行を合わせて実行エラーが0件）を1つでも満たさない場合は、手順8の記録をローカルの報告 `.sdd/reports/interview-open-items/task-4-report.md` にだけ書き、評価文書はコミットせず、未完了として `NEEDS_CONTEXT` を返す。実行する側が人と相談し、範囲の中で skill を直す場合は Task 1 と Task 3 の範囲でやり直し、新しい実行の依頼を受けてからこの Task を再実行する（古い結果は `.sdd/evals/<ラベル>-superseded-<n>/` へ移す）。上限額を使い切った場合は止めて相談する。
10. 生の結果と `.sdd/` はコミットしない。

### Verification

- `AC-10`: 実行前に `[CONTEXT]` にあった人の依頼の文面を報告に引用し、2つの実行それぞれの上限額が含まれ、各 `--max-cost-usd` の値がその額以下であることを確かめる。依頼の文面なしにモデルを呼んだ形跡、または額が示されていない実行がある場合は不合格とする。実行ごとの記録額（`costUsd` と `judgeCostUsd` の合計）を報告する。
- `AC-11`: `interview-alignment-3b-after` の `meta.json` で `partial` が偽、`model` が `claude-sonnet-5-5`、`claudeVersion` が `2.1.331`、`runs` が3、`caseFilter` が手順2の glob、コマンドに `-j 1` と `--keep-temp` があること、`result.json` の課題の集合が `interview-alignment-3a-after` と同じ10課題であることを使い捨てのスクリプトで確かめる。`evidence/` に30件の `trace.jsonl` があり、それぞれ元の `tracePath` とバイト単位で一致すること、手順2の記録（`glob-check-3b.txt`）が10課題だけに当たる結果を示していることも確かめる。出力を残す。
- `AC-12`: `interview-alignment-3b-after-new` の `meta.json` で同じ条件（`partial` 偽、モデル、版、`runs` 3、`-j 1`、`--keep-temp`）、`caseFilter` が `save-open-item-after-ask`、`revision` が `interview-alignment-3b-after` と同じであること、`result.json` の課題が `save-open-item-after-ask` だけであること、`evidence/` に3件の `trace.jsonl` があり元と一致することを確かめる。出力を残す。
- `AC-13`: 2つの `result.json` で、11課題の各3回が `passed` 真かつ `error` が空であり、33回すべての `error` が空であることを確かめる。課題ごとの合格回数を報告に残す。1つでも満たさなければ、この Task を完了にしない。
- `AC-14`: `compare` が「比較できない」を出さずに終わったこと、評価文書の「変更後の評価」の小節に `compare` の出力、課題ごとの合格回数と費用、悪化の疑いがある課題、`agent-decisions-section` を参考扱いにした理由、新しい課題に比べる相手がないことが書かれ、数値が両方の `result.json` と一致することを使い捨てのスクリプトで確かめる。出力を残す。
- `AC-15`: 「回ごとの記録」に `explain-terms`、`assumption-not-agreement`、`agent-decisions-section`、`save-open-item-after-ask` の各3回の行があり、手順7の項目がすべて埋まっていること、その値が操作記録から再計算した値と一致することを使い捨てのスクリプトで確かめる。「AI 採点の根拠」の抜粋が `result.json` の `evidence` に（空白を正規化して）現れることも確かめる。出力を残す。
- `AC-17`: `git diff --name-only BASE..HEAD`（`BASE` は Task の開始時の `HEAD`）が `docs/evaluations/interview-alignment.md` だけで、`git ls-files .sdd` が空であること、`git diff --name-only BASE..HEAD -- evals hooks scripts adapters skills docs/sdd/specs docs/sdd/plans` が空であることを確かめる。出力を残す。

## Task 5: Record the human checks and update the roadmap

**Spec and dependencies:** `docs/sdd/specs/2026-12-07-interview-open-items-split-run-design.md` の「規則の対応表」（人の確認）、「変更後の評価」（悪化の疑いの判断、Spec 3 と Spec 3a の AC-10 の記録）、「未決事項」（依頼文を変えた `agent-decisions-section` の扱い）、「影響を受けるファイル」（ロードマップ）。Spec 3 の AC-10 は `docs/sdd/specs/2026-12-03-interview-alignment-design.md`、Spec 3a の AC-10 は `docs/sdd/specs/2026-12-04-interview-followup-design.md` にある。ロードマップは `docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md`。Task 3 の対応表と、Task 4 の比較、回ごとの記録、AI 採点の根拠がコミット済みで、Task 4 が合格の条件を満たしていることが前提。

**Deliverable:** 実行する側が、Task 3 の対応表と Task 4 の記録を人に見せ、次の答えを `[CONTEXT]` で渡す。答えがない場合は、何も書かず `NEEDS_CONTEXT` を返す。人の答えを推測して書かない。

- 対応表を読んだ結果（問題なし、または問題のある行と扱い）。移した文がない場合は、その記録を読んだ結果。
- AI 採点ごとに、判定が根拠と一致するか。`explain-terms` の質問が平易で、選択肢ごとに利用者にとって何が変わるかが分かるかの人の判断を含む。
- 悪化の疑いがある課題ごとの判断（受け入れるか）と、受け入れる場合の理由。悪化の疑いがない場合は、その確認。
- 依頼文を変えた `agent-decisions-section` の結果で、Spec 3 と Spec 3a の未達の条件を満たしたとみなすか。

`docs/evaluations/interview-alignment.md` の「Spec 3b の評価」の節に「人の確認」の小節を足し、上の答えを人の答えのとおりに書く。続けて「Spec 3 と Spec 3a の完了」の小節を足し、Spec 3 の AC-10 と Spec 3a の AC-10 を満たしたかどうかを、Spec 3b の変更後の結果（ラベル、revision、該当課題の合格回数）と人の判断のとおりに書く。人が対応表や判定に問題を挙げた場合、または悪化を受け入れなかった場合は、ロードマップを更新せず、その内容を報告して `NEEDS_CONTEXT` を返す。

すべて受け入れられた場合は、ロードマップの Spec 3、Spec 3a、Spec 3b の状態の行、冒頭の「先行修正と Spec の分割」の状態の文、「依存関係と設計順」の Spec 3b の状態の文だけを、人の判断に合わせて変える。Spec 3b の状態の行には、置き換えの設計書、この plan、評価の記録へのリンクを置く。Spec 3 と Spec 3a を完了と書くのは、人がそうみなすと答えた場合だけとする。次に設計するのは Spec 4 と書く。Markdown を編集した後、HTML は1回の書き込みで本文と digest を同時に直す（digest が最新になった HTML への追加の編集は hook が拒否する）。`python3 scripts/html-docs check --paths docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.html` を通す。

### Verification

- `AC-07`: 「人の確認」の小節に対応表の確認結果があり、`[CONTEXT]` の人の答えと一致することを確かめる。答えの文面を報告に引用する。
- `AC-14`: 悪化の疑いがある課題ごとに人の判断が記録され、受け入れた悪化には承認と理由があることを確かめる。悪化の疑いがなかった場合は、その確認が記録されていることを確かめる。人の答えにない判断が書かれていれば不合格とする。
- `AC-15`: AI 採点ごとに、人が根拠を読んで判定と一致するかを答えた結果が記録されていることを確かめる。人の答えにない判断が書かれていれば不合格とする。
- `AC-16`: 「Spec 3 と Spec 3a の完了」の小節が、変更後の結果のラベルと revision、該当課題の合格回数、Spec 3 の AC-10 と Spec 3a の AC-10 のそれぞれを満たしたかどうか、`agent-decisions-section` の依頼文の変更の扱いについての人の判断を書いていることを確かめる。合格回数が2つの `result.json` と一致することを使い捨てのスクリプトで確かめる。人の答えにない判断が書かれていれば不合格とする。出力を残す。
- `AC-17`: `git diff BASE..HEAD -- docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md` の変更が上の行と文だけであること、`git diff --name-only BASE..HEAD` が `docs/evaluations/interview-alignment.md` とロードマップの Markdown と HTML に限られること、`git diff --name-only BASE..HEAD -- evals hooks scripts adapters skills docs/sdd/plans` とロードマップ以外の `docs/sdd/specs` の差分が空であること、`html-docs check` が `allow` を返すことを確かめる。出力を残す。
- `AC-18`: `uv run --with pytest pytest` で全テストを実行し、すべて通ることを確かめる。通った件数を残す。
