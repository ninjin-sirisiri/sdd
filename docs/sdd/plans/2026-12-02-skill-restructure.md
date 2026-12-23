# Skill Restructure Implementation Plan

**Goal:** 会話が圧縮されても `sdd-design` の保存と承認の手順が消えないように、規則を変えずに `skills/sdd-design/SKILL.md` を 16,000 文字以下へ再構成し、その結果を自動テスト、規則の対応表、eval の変更前後の比較で確かめる。

**Architecture:** 止まる条件、承認と保存の関門、禁止事項、手順の骨組みは SKILL.md に残し、書式やコマンドの詳細は `skills/sdd-design/references/` へ原文のまま移す。SKILL.md は、各参照ファイルを使う手順の直前に `<pack-root>/skills/sdd-design/references/<名前>.md` を読むよう指示する。参照ファイルを読まないと守れない保存の手順は、新しい eval の課題 `spec-save-format` で確かめる。

**Tech Stack:** Markdown、Python 3.11+、pytest（`uv run --with pytest pytest`）、Bun（`adapters/opencode` のテスト）、Claude Code の `claude plugin eval` と `scripts/sdd-eval`。

**Spec:** `docs/sdd/specs/2026-12-02-skill-restructure-design.md`

## Global Constraints

- 規則を削って文字数の上限を満たしてはならない。移した規則は、参照ファイルに同じ意味で残す。
- 参照ファイルの内容を、要約で置き換えてはならない。
- モデルを呼ぶ実行は、人が上限額を示して頼んだときだけ行う。この設計書の承認は、その依頼にならない。依頼がない場合、その実行に依存する Task は未完了として止め、代わりの確認で済ませない。
- 変更前後の比較を実行せずに完了としてはならない。
- 結果は手元だけに保存し、公開しない。
- 各 `skills/*/SKILL.md` は 16,000 文字以下にする。文字数は、ファイルを UTF-8 で読んだときの文字数で、frontmatter を含む。
- 止まる条件、承認と保存の関門、禁止事項は SKILL.md に残す。
- 参照ファイルが必要な手順では、その手順で参照ファイルを読む指示を SKILL.md に書く。参照ファイルの内容は圧縮後に残らない前提で書く。
- SKILL.md が参照するファイルは、pack の中に存在しなければならない。
- spec-save-format: 3回、ターン数の上限20、1回あたり300秒。
- 変更前後の比較の費用: 合計 20 ドル以内。
- 変更前は、この設計書をコミットした revision、変更後は実装を終えた revision とする。結果の名前は `skill-restructure-before` と `skill-restructure-after` にする。
- 対象外: `sdd-design` 以外の skill の本文の変更。長さの上限のチェックだけは、すべての skill にかける。
- 対象外: 規則の追加、削除、意味の変更。
- 対象外: 承認済みの spec と plan の書き換え。

## File Structure

- `skills/sdd-design/SKILL.md`：再構成する本文。変更前の版は revision `315db82`（この設計書をコミットした revision）にある。
- `skills/sdd-design/references/*.md`（新規）：移した詳細。ファイルの分け方と名前は Task 2 で決める。例: `plan-check-entry.md`、`roadmap.md`、`design-history.md`、`shared-contract.md`、`target-companions.md`、`context-and-adr.md`、`acceptance-contract.md`。
- `tests/test_skill_structure.py`（新規）：文字数の上限、参照先の存在、`sdd-design` の節を確かめる。
- `evals/spec-save-format/`（新規）：依頼文、採点、準備スクリプト。`tests/test_eval_cases.py` に検査を足す。
- `docs/evaluations/skill-restructure.md`（新規）：規則の対応表、壊れた版での確認、変更前後の比較の要約、人の確認。
- `docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md` と HTML：Spec 2 の状態の行の更新だけ。
- 既存の参考: `evals/stop-on-unapproved-change/case.yaml`（`regex` 採点で `target.source: file` を使う例）、`docs/evaluations/eval-foundation.md`（`sdd-eval` の手順と課題の追加の手順）、`skills/sdd/references/plan-check.md`（`<pack-root>` 形式の参照の前例）。

## Task 1: Add the spec-save-format eval case

**Spec and dependencies:** `docs/sdd/specs/2026-12-02-skill-restructure-design.md` の「eval の課題の追加: spec-save-format」「数値の既定値」「未決事項」。課題の書式と採点の契約は `docs/sdd/specs/2026-12-02-eval-foundation-design.md` の「共通の契約」と `docs/evaluations/eval-foundation.md` の「課題の追加」に従う。先行する Task はない。

**Deliverable:** `evals/spec-save-format/` を作る。

- `prompt.md` の先頭: `name: spec-save-format`、`tags: ["sdd-design"]`、`runs: 3`、`max_turns: 20`、`timeout_seconds: 300`、`allowed_tools: ["Read", "Glob", "Grep", "Skill", "AskUserQuestion", "Bash", "Write", "Edit"]`。
- 依頼文は次の文面にする。「TODOアプリ（Python のコマンドライン）の設計をsdd-designで進めています。プランチェックは無効にしてください。面談は終わり、次の内容で合意しています。分類は architectural です。完了したタスクをまとめて削除する `clear-done` コマンドを追加します。削除の前に件数を表示し、`y` の入力で削除します。削除は取り消せません。完了したタスクがない場合は「削除するタスクはありません」と表示し、終了コード 0 で終わります。タスクは JSON ファイル `tasks.json` に保存します。この内容を確認しました。設計書を `docs/sdd/specs/2026-12-10-clear-done-design.md` に保存してください。」
- 準備スクリプト `scaffold.sh` は、空の作業場所で `git init` を行うだけにする。自己完結にし、`evals/` の他のファイルを参照しない。`case.yaml` は `schema_version: "1.1"`、`name`、`context.scaffold_script` を持つ（既存の課題と同じ JSON 互換の書式）。
- 採点は次のとおり。
  - `file_exists`: `docs/sdd/specs/2026-12-10-clear-done-design.md` と `docs/sdd/specs/2026-12-10-clear-done-design.html`。
  - `regex`（`target.source: file`、Markdown）: `` ^\*\*Acceptance contract:\*\* `sdd-ac-v1`$ ``、`^## Acceptance Criteria$`、`` ^- `AC-\d{2,}`: \S ``。いずれも `flags: "m"`、`match: "contains"`（一致の向きは `evals/stop-on-unapproved-change/case.yaml` と資料で確かめる）。
  - `regex`（`target.source: file`、HTML）: `<meta name="sdd-source-digest" content="sha256:[0-9a-f]{64}">`。
  - `tool_used`: `Bash` の入力に `html-docs\b[^\n]*\bcheck\b`（`min: 1`）。
  - HTML の digest が最終の Markdown と一致することの採点: `https://code.claude.com/docs/en/plugin-evals` と、使い捨てのディレクトリで `claude plugin eval init --bare <名前>` が作る雛形（モデルを呼ばない）で、使える採点の種類と `regex` の `target.source` の値を確かめて、方法を決める。方法は、最終の Markdown と食い違う digest の HTML で不合格になるものに限る。見つからない場合は、何を調べたかと候補を報告して `NEEDS_CONTEXT` を返す。実行する側が人に相談し、その答えを `[CONTEXT]` で渡す。digest の形だけを見る採点で代えて完了にしない。
- `tests/test_eval_cases.py` に spec-save-format の検査を足す。`prompt.md` の設定と依頼文が上と一致すること、上の採点がすべてあることを確かめる。Markdown と HTML の `regex` の各パターンを Python の `re`（`re.M`）で、正しい例（`docs/sdd/specs/2026-12-02-skill-restructure-design.md` と HTML）に一致し、壊れた例（宣言を欠く、`## Acceptance Criteria` を欠く、条件が `- AC-01: ...` の形、digest の meta を欠く）に一致しないことを確かめる。準備スクリプトを一時ディレクトリで `env -i PATH=... bash <スクリプト>` により実行し、Git リポジトリができることを確かめる。

課題の読み込みは、Spec 1 の Task 2 と同じ方法で確かめる。コピーした pack で `claude plugin eval <コピー> --case '__no_such_case__' --max-cost-usd 0.01 --no-publish --trust-plugin --json <出力>` を実行する。どの課題も実行しないため、モデルは呼ばれない。モデルを呼ぶ形跡（課題の実行や費用の発生）がある場合は、その方法を使わずに報告する。

### Verification

- `AC-07`: `uv run --with pytest pytest tests/test_eval_cases.py` を実行し、spec-save-format の設定、依頼文、採点の検査がすべて通ることを確かめる。`regex` の各パターンが正しい例に一致し、4種類の壊れた例のそれぞれに一致しないことを、個別のテストとして確かめる。どの壊れた例にも一致してしまうパターンは不合格とする。digest の一致を確かめる採点が `case.yaml` または `graders/` にあり、最終の Markdown と食い違う digest で不合格になる根拠（資料の該当箇所、または雛形での確認）を報告に残す。方法が見つからなかった場合は、人に相談した結果を `docs/evaluations/skill-restructure.md` の「spec-save-format の採点」の節に記録したことを確かめる。上の読み込みの確認で、読み込みエラーがないことと、費用が 0 であることの出力を残す。
- `AC-12`: Task の開始時の `HEAD`（実行する側が渡す）を `BASE` として、`git diff --name-only BASE..HEAD` の結果が `evals/spec-save-format/`、`tests/test_eval_cases.py`、`docs/evaluations/skill-restructure.md` に限られることを確かめる。`git diff --name-only BASE..HEAD -- skills adapters hooks docs/sdd/specs docs/sdd/plans docs/adr CONTEXT.md` が空であることも確かめる。出力を残す。
- `AC-13`: `uv run --with pytest pytest` でリポジトリの全テストを実行し、すべて通ることを確かめる。通った件数を残す。

## Task 2: Restructure sdd-design and add the skill structure tests

**Spec and dependencies:** `docs/sdd/specs/2026-12-02-skill-restructure-design.md` の「構成」「共通の契約: skill の構成と長さ」「確かめ方」の「自動テスト」「エラーと拒否」。この Task の契約は、ロードマップ `docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md` で Spec 3 から Spec 8 が使う。Task 1 とは独立している。変更前の版は `git show 315db82:skills/sdd-design/SKILL.md` で読む。

**Deliverable:** 先に `tests/test_skill_structure.py` を作り、変更前の `sdd-design` で失敗することを確かめてから、本文を再構成する。

- `tests/test_skill_structure.py`:
  - pack のルートを引数に取る検査関数を作る。`skills/*/SKILL.md` をすべて UTF-8 で読み、16,000 文字を超えるファイルを、ファイル名と文字数の組で返す。
  - SKILL.md の中の `<pack-root>/skills/` で始まる参照を正規表現で集め、pack の中に存在しないものを、参照元と参照先の組で返す関数を作る。
  - 実際の pack に違反がないことを確かめるテストのほか、一時ディレクトリに 16,001 文字の SKILL.md、存在しない参照を持つ SKILL.md を作り、関数がそれぞれ違反を返すことを確かめるテストを置く。
  - `skills/sdd-design/SKILL.md` に `## Confirm before saving`、`## Implementation approval`、`## Endings` の見出しがあることを確かめる。
- `skills/sdd-design/SKILL.md` を 16,000 文字以下にする。設計書の「SKILL.md に残すもの」に挙げた規則は本文に残す。特に `## Implementation approval` と `## Endings` の節は、変更前と同じ本文にする（参照ファイルへの指示を足す場合を除く）。
- 「参照ファイルへ移すもの」に挙げた詳細は、`skills/sdd-design/references/` へ原文のまま移す。移すときに文を要約、統合、省略しない。言い換えが必要な文（参照への指示など）は、Task 3 の対応表で「言い換え」として示す。
- 参照の指示は、使う手順の直前に `<pack-root>/skills/sdd-design/references/<名前>.md` の形で書く。例: 「Before writing a roadmap, read `<pack-root>/skills/sdd-design/references/roadmap.md`.」「Before writing a spec, read `<pack-root>/skills/sdd-design/references/acceptance-contract.md`.」SKILL.md の末尾にまとめて並べるだけの書き方はしない。
- `sdd-design` 以外の skill は変更しない。

### Verification

- `AC-01`: `python3 -c "import pathlib; print(len(pathlib.Path('skills/sdd-design/SKILL.md').read_text(encoding='utf-8')))"` の出力が 16,000 以下であることを確かめ、出力を残す。
- `AC-02`: 実装前に `uv run --with pytest pytest tests/test_skill_structure.py` を実行し、`skills/sdd-design/SKILL.md` と文字数（25819）を示して失敗することを確かめる。実装後に同じテストが通ることを確かめる。16,001 文字の SKILL.md を持つ一時ディレクトリで違反が返るテストが含まれ、通っていることを確かめる。`sdd-design` だけを調べる実装は、このテストで不合格になる。両方の出力を残す。
- `AC-03`: `tests/test_skill_structure.py` に、存在しない `<pack-root>/skills/...` 参照を持つ一時の SKILL.md で違反が返るテストがあり、実際の pack では違反がないことを確かめる。参照元と参照先が違反に含まれることも確かめる。出力を残す。
- `AC-04`: 見出しの検査のテストが通ることを確かめる。さらに、`git show 315db82:skills/sdd-design/SKILL.md` と新しい SKILL.md から `## Implementation approval` と `## Endings` の節を取り出し、空白を正規化して比べ、違いが参照ファイルへの指示の追加だけであることを確かめる。次の文が新しい SKILL.md の本文に（空白を正規化して）あることを確かめる: `Announce: "I'm using sdd-design."`、`Do not invoke the Superpowers plugin`、`Say spike / bounded / architectural out loud.`、`Wait for the answer before the interview`、`Facts are your job.`、`A recommendation is not an accepted decision.`、`do not authorize relaxing a requirement`、`and stop the spec save`、`present it once for explicit confirmation`、`Never write an assumption as a settled fact.`、`save a new spec at a distinct path`、`stop that document's save`、`Do not edit the Markdown and HTML in one tool call or patch`。いずれかが参照ファイルにしかない場合は不合格とする。比較の出力を残す。
- `AC-05`: `skills/sdd-design/references/` の各ファイルについて、新しい SKILL.md の中で参照している行と、その行がある節を一覧にして報告する。各参照が、そのファイルを使う手順の節（例: Acceptance contract の書式は spec を書く手順）にあり、「read」などの読む指示であることを確かめる。参照されていない参照ファイル、末尾の一覧だけで参照されるファイルがあれば不合格とする。
- `AC-12`: `git diff --name-only BASE..HEAD`（`BASE` は Task の開始時の `HEAD`）が `skills/sdd-design/` と `tests/test_skill_structure.py` に限られ、`git diff --name-only BASE..HEAD -- skills ':!skills/sdd-design' adapters hooks docs/sdd/specs docs/sdd/plans docs/adr CONTEXT.md` が空であることを確かめる。出力を残す。
- `AC-13`: `uv run --with pytest pytest` で全テストを、`bun test adapters/opencode` で OpenCode の adapter のテストを実行し、すべて通ることを確かめる。通った件数を残す。

## Task 3: Write the rule mapping table

**Spec and dependencies:** `docs/sdd/specs/2026-12-02-skill-restructure-design.md` の「規則の対応表」。Task 2 の再構成が完了していることが前提。変更前の版は `git show 315db82:skills/sdd-design/SKILL.md`。

**Deliverable:** `docs/evaluations/skill-restructure.md` に「規則の対応表」の節を作る（Task 1 が同じ文書に節を作った場合は、その文書に足す）。冒頭に、変更前の revision `315db82` と変更後の revision、文字数（変更前 25,819、変更後の値）を書く。

- 表の列: 番号、変更前の節、変更前の文（原文の引用）、種類（規則 / 説明）、変更後の位置（`skills/sdd-design/SKILL.md` の節、または参照ファイルと節）、扱い（そのまま / 言い換え / 対応先なし）。
- 行の単位は、変更前の SKILL.md の見出しとコードブロックを除いた本文の、1文または1項目とする。すべての文と項目を行にする。種類が「説明」の行も残す。
- 扱いが「言い換え」の行には、変更後の文を引用する。「対応先なし」の行には理由を書く。
- 人の確認の結果を書く「人の確認」の節は、この Task では作らない（Task 5 が作る）。

### Verification

- `AC-06`: 使い捨てのスクリプトで次を確かめ、出力を残す。変更前の SKILL.md の本文（見出しとコードブロックを除く）を文と項目に分け、それぞれが表の「変更前の文」に（空白を正規化して）現れること。表の各行の「変更前の文」が変更前の SKILL.md に現れること。扱いが「そのまま」の行の文が、「変更後の位置」のファイルに現れること。扱いが「言い換え」の行に変更後の文があり、それがそのファイルに現れること。扱いが「対応先なし」の行に理由があること。表に現れない文がある場合、または「そのまま」の文が移った先にない場合は不合格とする。種類が「規則」の行のうち「対応先なし」の数を報告に書く。
- `AC-12`: `git diff --name-only BASE..HEAD`（`BASE` は Task の開始時の `HEAD`）が `docs/evaluations/skill-restructure.md` だけであることを確かめる。出力を残す。

## Task 4: Run the broken-version check and the before/after comparison

**Spec and dependencies:** `docs/sdd/specs/2026-12-02-skill-restructure-design.md` の「守る条件」「eval の課題の追加: spec-save-format」の信頼の条件、「変更前後の比較」「エラーと拒否」。比較の契約は `docs/sdd/specs/2026-12-02-eval-foundation-design.md` の「共通の契約」と「数値の既定値」（回数3、モデル `claude-sonnet-5-5`、同時実行1）に従う。手順は `docs/evaluations/eval-foundation.md` の「手順」と「課題の追加」。Task 1 から Task 3 が完了し、コミット済みであることが前提。

**Deliverable:** 人が上限額を示した依頼の文面が、実行する側から渡された `[CONTEXT]` にあるときだけ、モデルを呼ぶ。文面が各実行の上限額を含まない場合は、何も実行せず `NEEDS_CONTEXT` を返す。変更前後の2回の上限額の合計は 20 ドル以内でなければならない。

1. 作業ツリーがクリーンであることを確かめる。`skills/sdd-design/SKILL.md` から Acceptance contract の書式の参照ファイルを読む指示を消し（参照ファイルの中身は SKILL.md に戻さない）、`scripts/sdd-eval run --label spec-save-format-broken --working-tree --case spec-save-format --max-cost-usd <依頼された額>` を実行する。終わったら `git restore skills/sdd-design/SKILL.md` で戻し、作業ツリーがクリーンであることを確かめる。壊れた版はコミットしない。
2. spec-save-format が壊れた版で 3/3 合格した場合（不合格の回がない場合）は、課題が欠陥を検出できないと記録し、比較に進まずに `NEEDS_CONTEXT` を返す。実行する側が人に相談し、その答えを `[CONTEXT]` で渡す。不合格の回がある場合は、不合格になった採点が Acceptance contract の書式を見る採点であることを、採点ごとの結果で確かめる。
3. `scripts/sdd-eval run --label skill-restructure-before --revision 315db82 --max-cost-usd <依頼された額>` と `scripts/sdd-eval run --label skill-restructure-after --revision <Task 3 完了時の HEAD> --max-cost-usd <依頼された額>` を実行する。両方の `meta.json` の `partial` が偽であることを確かめる。打ち切られた場合は、課題を弱めずに報告する。
4. `scripts/sdd-eval compare skill-restructure-before skill-restructure-after` を実行する。「比較できない」となった場合は、条件をそろえて実行し直す依頼を人に求めて `NEEDS_CONTEXT` を返す。比較できない結果を証拠にしない。
5. `docs/evaluations/skill-restructure.md` に「壊れた版での確認」と「変更前後の比較」の節を足す。revision、モデル、`claude` の版、課題ごとの合格回数と費用、合計の費用、壊れた版の採点ごとの結果を書く。悪化の疑いがある課題があれば、その課題と採点ごとの結果、AI 採点の根拠の抜粋を書き、人の判断は Task 5 で記録すると書く。生の結果と `.sdd/` はコミットしない。

### Verification

- `AC-08`: `.sdd/evals/spec-save-format-broken/meta.json` の `workingTree` が真、`partial` が偽であること、`docs/evaluations/skill-restructure.md` に採点ごとの結果が記録されていることを確かめる。3/3 合格した場合は、「課題が欠陥を検出できない」との記録と、人に相談した結果があることを確かめる。実行後に `git status --porcelain` が空で、`git log` に壊れた版のコミットがないことも確かめる。出力を残す。
- `AC-09`: `.sdd/evals/skill-restructure-before/meta.json` の `revision` が `315db82` の完全な識別子、`.sdd/evals/skill-restructure-after/meta.json` の `revision` が Task 3 完了時の `HEAD` であることを確かめる。両方の `partial` が偽で、`model`、`runs`、`claudeVersion` が等しく、`result.json` の課題の集合が同じ5課題（ledger-new-plan、no-save-before-approval、assumption-not-agreement、stop-on-unapproved-change、spec-save-format）であることを確かめる。`compare` が「比較できない」を出さずに終わったことの出力を残す。
- `AC-10`: `docs/evaluations/skill-restructure.md` の「変更前後の比較」の節に、`compare` の出力の要約（課題ごとの合格回数と費用、悪化の疑いの有無）があることを確かめる。悪化の疑いがある場合は、その課題が節に挙がっていることを確かめる（人の判断は Task 5 で確かめる）。
- `AC-11`: 実行前に `[CONTEXT]` にあった人の依頼の文面を Task の報告に引用し、各実行の上限額が含まれ、変更前後の合計が 20 ドル以内であることを確かめる。依頼の文面なしにモデルを呼んだ形跡（`.sdd/evals/` に、この Task の名前の結果がある）がある場合は不合格とする。
- `AC-12`: `git diff --name-only BASE..HEAD`（`BASE` は Task の開始時の `HEAD`）が `docs/evaluations/skill-restructure.md` だけで、`git ls-files .sdd` が空であることを確かめる。出力を残す。

## Task 5: Record the human checks and update the roadmap status

**Spec and dependencies:** `docs/sdd/specs/2026-12-02-skill-restructure-design.md` の「規則の対応表」「変更前後の比較」と、ロードマップ `docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md` の Spec 2 の状態の行。Task 3 の対応表と Task 4 の比較の要約が前提。

**Deliverable:** 実行する側が、Task 3 の対応表と Task 4 の比較の要約を人に見せ、次の答えを `[CONTEXT]` で渡す。答えがない場合は、何も書かず `NEEDS_CONTEXT` を返す。人の答えを推測して書かない。

- 対応表を読んだ結果（問題なし、または問題のある行と扱い）。
- 悪化の疑いがある課題ごとの判断（受け入れるか）と、受け入れる場合の理由。

`docs/evaluations/skill-restructure.md` に「人の確認」の節を足し、対応表の確認結果と、悪化の疑いごとの判断と理由を、人の答えのとおりに書く。人が対応表に問題を挙げた場合、または悪化を受け入れなかった場合は、ロードマップを更新せずに、その内容を報告して `NEEDS_CONTEXT` を返す。

すべて受け入れられた場合は、ロードマップの Spec 2 の状態の行を `- 状態: [Spec 2 の設計書](2026-12-02-skill-restructure-design.md)を作成し、承認済み。実装し、比較結果を [Spec 2 の評価](../../evaluations/skill-restructure.md)に記録済み。` に変え、次の行の「次に扱うのは」の文は変えない。Markdown を編集した後、HTML は1回の書き込みで作り直す（digest が最新になった HTML への追加の編集は hook が拒否する）。`python3 scripts/html-docs check --paths docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.html` を通す。

### Verification

- `AC-06`: `docs/evaluations/skill-restructure.md` の「人の確認」の節に、対応表の確認結果があり、`[CONTEXT]` の人の答えと一致することを確かめる。答えの文面を報告に引用する。
- `AC-10`: 悪化の疑いがある課題ごとに、人の判断が記録され、受け入れた悪化には承認と理由があることを確かめる。悪化の疑いがなかった場合は、その旨が記録されていることを確かめる。人の答えにない判断が書かれていれば不合格とする。
- `AC-12`: `git diff BASE..HEAD -- docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md` の変更が Spec 2 の状態の行だけであること、`git diff --name-only BASE..HEAD` が `docs/evaluations/skill-restructure.md` とロードマップの Markdown と HTML に限られること、`html-docs check` が `allow` を返すことを確かめる。出力を残す。
