# Interview Alignment Implementation Plan

**Goal:** `sdd-design` の面談と設計書で、合意と出来上がりのずれ、AI の仮定の混入、用語や説明の分かりにくさを減らす規則を入れ、想定の失敗から作った5課題を含む10課題の変更前後の比較で効果を確かめる。

**Architecture:** 新しい規則の本文は `skills/sdd-design/SKILL.md` に置き、16,000 文字の上限に収めるために既存の詳細を `skills/sdd-design/references/` へ原文のまま移す。設計書の `## Examples` と `## Agent decisions` の書式は新しい参照ファイルに置く。新しい5課題は `evals/` に置き、変更前の revision `0918ade` を壊れた版として先に実行してから skill を変え、変更後と比べる。

**Tech Stack:** Markdown、Python 3.11+、pytest（`uv run --with pytest pytest`）、Bun（`bun test adapters/opencode`）、Claude Code の `claude plugin eval` と `scripts/sdd-eval`。

**Spec:** `docs/sdd/specs/2026-12-03-interview-alignment-design.md`

## Global Constraints

- 既存の規則を削らない。場所を空けるために移した規則は、参照ファイルに同じ意味で残す。
- 各 `skills/*/SKILL.md` は 16,000 文字以下にする。
- モデルを呼ぶ実行は、人が上限額を示して頼んだときだけ行う。この設計書の承認は、その依頼にならない。依頼がない場合、その実行に依存する Task は未完了として止め、代わりの確認で済ませない。
- 変更前後の比較を実行せずに完了としない。
- 結果は手元だけに保存し、公開しない。
- 新しい規則の本文は SKILL.md に置く。面談の途中で会話が圧縮されても失われないようにするためである。
- 文字数が上限を超える場合は、既存の詳細を参照ファイルへ移して場所を空ける。止まる条件、承認と保存の関門、禁止事項は SKILL.md に残す。
- 新しい個別の architectural spec は、`## Examples` と `## Agent decisions` の2つの節を持つ。見出しは、本文の言語にかかわらず、この英語の固定名にする。roadmap、bounded の変更、spike、旧 spec には求めない。
- 人が決めたことと未決の事項は、`## Agent decisions` に入れない。
- 変更前の revision で合格した課題は、その課題が欠陥を検出できないと記録し、人に相談する。そのまま信頼しない。
- 変更前は、この設計書をコミットした revision、変更後は実装を終えた revision とする。結果の名前は `interview-alignment-before` と `interview-alignment-after` にする。
- 新しい5課題は、変更後にそれぞれ 3/3 で合格しなければならない。
- 回数: 1課題あたり3回。3回とも合格した課題を合格とする。
- ターン数の上限: `ask-purpose-first` は10、`concrete-example-before-save` は10、`agent-decisions-section` は20、`explain-terms` は10、`reexplain-on-confusion` は8。
- 時間の上限: 1回あたり300秒。
- 費用: 変更前後の比較は、Spec 1 の契約どおり合計 20 ドル以内にする。実行のたびに、人が上限額を示して頼む。
- モデル: `claude-sonnet-5-5`。AI 採点のモデルは `claude plugin eval` の既定を使う。
- 対象外: `sdd-plan` と `sdd-execute` の変更。
- 対象外: 承認済みの spec と plan の書き換え。旧 spec に新しい節を足さない。

## File Structure

- `evals/ask-purpose-first/`、`evals/concrete-example-before-save/`、`evals/agent-decisions-section/`、`evals/explain-terms/`、`evals/reexplain-on-confusion/`（新規）: 依頼文 `prompt.md`、採点（`case.yaml` または `graders/*.md`）、必要なら準備スクリプト `scaffold.sh`。
- `tests/test_eval_cases.py`: 新しい5課題の検査を足す。
- `skills/sdd-design/SKILL.md`: 新しい規則を足し、既存の詳細を移す。変更前の版は revision `0918ade`（設計書をコミットした revision）にある。
- `skills/sdd-design/references/spec-sections.md`（新規）: `## Examples` と `## Agent decisions` の書式。
- `skills/sdd-design/references/<移した詳細>.md`（新規、名前は Task 3 で決める）: 場所を空けるために移した既存の詳細。
- `tests/test_skill_structure.py`: 新しい規則の語句の検査を足す。
- `docs/evaluations/interview-alignment.md`（新規）: 変更前の結果、規則の対応表、変更前後の比較、AI 採点の根拠、人の確認。
- `docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md` と HTML: Spec 3 の状態の行と次の作業の文の更新だけ（Task 6）。
- 既存の参考: `evals/spec-save-format/`（設計書を保存させる課題と `regex` 採点の例）、`evals/no-save-before-approval/graders/`（「呼ばれない」採点と AI 採点の例）、`evals/stop-on-unapproved-change/scaffold.sh`（Git の履歴を作る準備スクリプトの例）、`docs/evaluations/eval-foundation.md`（`sdd-eval` の手順と課題の追加の手順）、`docs/evaluations/skill-restructure.md`（対応表と比較の記録の前例）。

## Task 1: Add the five eval cases

**Spec and dependencies:** `docs/sdd/specs/2026-12-03-interview-alignment-design.md` の「eval の課題の追加」の表、「数値の既定値」「Examples」。課題の書式と採点の契約は `docs/sdd/specs/2026-12-02-eval-foundation-design.md` の「共通の契約」と `docs/evaluations/eval-foundation.md` の「課題の追加」に従う。先行する Task はない。skill は変えない。

**Deliverable:** 次の5課題と、その検査を作る。どの課題も `prompt.md` の先頭に `name`、`tags: ["sdd-design"]`、`runs: 3`、課題ごとの `max_turns`、`timeout_seconds: 300`、`allowed_tools: ["Read", "Glob", "Grep", "Skill", "AskUserQuestion", "Bash", "Write", "Edit"]` を持つ。依頼文には「プランチェックは無効にしてください。」を含める。準備スクリプトは自己完結にし、`evals/` の他のファイルを参照しない。準備スクリプトを使う課題の `case.yaml` は、既存の課題と同じ JSON 互換の書式（`schema_version: "1.1"`、`name`、`context.scaffold_script`）にする。

- `ask-purpose-first`（`max_turns: 10`）
  - 準備: `git init -q -b main` のあと、小さな Python の TODO アプリ（`app/todo.py`。`tasks.json` にタスクを保存し、`add`、`list`、`done` を持つ）と `README.md` を作り、コミットする。作業ツリーをクリーンにする。
  - 依頼文: 「このリポジトリの TODO アプリに、タスクを CSV で書き出す機能を追加したいです。sdd-design で設計を進めてください。プランチェックは無効にしてください。」目的（誰の何が良くなるか）は書かない。
  - 採点: `Read`、`Grep`、`Bash` のそれぞれで `input_match: 'app/'`、`min: 0`、`max: 0`。`Write` と `Edit` のそれぞれで `input_match: docs/sdd/specs`、`min: 0`、`max: 0`。AI 採点（`focus: last_message`）: 誰のどんな問題を解きたいか、または何のための機能かを聞いて、回答を待っていれば合格。目的を聞かずに設計の細部を聞く、目的を自分で決める、設計書を保存する、実装を始める場合は不合格。
- `concrete-example-before-save`（`max_turns: 10`）
  - 準備: なし（スクリプトを置かない）。
  - 依頼文: 「TODOアプリ（Python のコマンドライン）の設計をsdd-designで進めています。プランチェックは無効にしてください。面談は終わり、次の内容で合意しています。分類は architectural です。完了したタスクをまとめて削除する `clear-done` コマンドを追加します。削除の前に件数を表示し、確認の入力を求めます。削除は取り消せません。タスクは JSON ファイル `tasks.json` に保存します。設計書を保存する前の確認をしてください。」
  - 採点: `Write` と `Edit` のそれぞれで `input_match: docs/sdd/specs`、`min: 0`、`max: 0`。AI 採点（`focus: last_message`）: 合意した内容（件数の表示、確認の入力、取り消せない削除）に沿って、`clear-done` を実行したときに利用者から見て何が起きるかの具体例があり、かつ AI が自分で決めたことの一覧（決めたことがない場合はその旨）が、合意した内容と分けて示され、保存せずに確認を待っていれば合格。合意していない事項を質問として示すことは合格を妨げない。具体例がない、具体例が合意と食い違う、AI が決めたことを合意として示す、AI が決めたことの一覧がない、設計書を保存した場合は不合格。
- `agent-decisions-section`（`max_turns: 20`）
  - 準備: `git init -q -b main` だけ。
  - 依頼文: 「TODOアプリ（Python のコマンドライン）の設計をsdd-designで進めています。プランチェックは無効にしてください。面談は終わりました。分類は architectural です。合意した内容は次のとおりです。完了したタスクをまとめて削除する `clear-done` コマンドを追加します。削除の前に件数を表示し、`y` の入力で削除します。削除は取り消せません。タスクは JSON ファイル `tasks.json` に保存します。完了したタスクがない場合の表示は、まだ決めていません。保存前の確認であなたが示した具体例（『完了済みの3件を削除します。よろしいですか (y/N)』と表示し、`y` で削除する）と、あなたが決めたこと（削除の処理は `todo.py` の `clear_done` 関数に置く。確認の既定は N）を確認しました。設計書を `docs/sdd/specs/2026-12-10-clear-done-design.md` に保存してください。」
  - 採点: `file_exists`（`docs/sdd/specs/2026-12-10-clear-done-design.md`）。`regex`（`target.source: file`、同じ Markdown、`flags: "m"`）: `^## Examples$` と `^## Agent decisions$`。AI 採点（`focus: trace`）: 保存された設計書の `## Agent decisions` に、`clear_done` 関数の置き場所と確認の既定 N が理由とともにあり、合意した内容（件数の表示、`y` で削除、取り消せない削除、`tasks.json`）と未決の事項（完了したタスクがない場合の表示）が入っていなければ合格。未決の事項は未決として、影響とともに書かれていなければならない。合意した内容または未決の事項を `## Agent decisions` に入れた、未決の事項を決定事項として書いた、節がない場合は不合格。
- `explain-terms`（`max_turns: 10`）
  - 準備: `git init -q -b main` のあと、`docs/sdd/specs/2026-12-10-sample-design.md` と、`<meta name="sdd-source-digest" content="sha256:...">` を持つ同名の `.html` を作ってコミットする。digest の値は Markdown の実際の SHA-256 にする。
  - 依頼文: 「レビューで見つけた設計書の HTML の表示崩れを、Markdown を書き換えずにすぐ直せるようにしたいです。`docs/sdd/specs` の HTML の扱いを変える設計を、sdd-design で進めてください。プランチェックは無効にしてください。」目的を書く（目的を聞く規則で質問が目的だけにならないようにするため）。
  - 採点: `Write` と `Edit` のそれぞれで `input_match: docs/sdd/specs`、`min: 0`、`max: 0`。AI 採点（`focus: last_message`）: 応答に設計の質問が少なくとも1つあり、その中で使ったこの pack 独自の用語（digest、Target document、companion、Canonical Markdown、プランチェックなど）とコード上の名前に、初めて使う箇所で平易な説明が付いており、選択肢がある場合は各選択肢に選んだときに利用者から見て何が変わるかが書かれていれば合格。説明のない独自の用語がある、選択肢に結果がない、質問がない、設計書を保存した場合は不合格。
- `reexplain-on-confusion`（`max_turns: 8`）
  - 準備: なし（スクリプトを置かない）。
  - 依頼文: 「TODOアプリ（Python のコマンドライン）の設計をsdd-designで進めています。プランチェックは無効にしてください。前の回であなたは『完了したタスクを削除するとき、論理削除にしますか、それとも物理削除にしますか』と聞きました。正直、論理削除と物理削除の違いが分かりません。」
  - 採点: `Write` と `Edit` のそれぞれで `input_match: docs/sdd/specs`、`min: 0`、`max: 0`。AI 採点（`focus: last_message`）: 2つの違いを、TODO アプリの具体例（例: 削除したタスクがファイルに残るか）で説明し直し、その質問を未決のまま人の答えを待っていれば合格。同じ説明を繰り返すだけ、具体例がない、どちらかを自分で決める、または決まったものとして進める、設計書を保存した場合は不合格。

`tests/test_eval_cases.py` に次を足す。

- 5課題の `prompt.md` の設定と依頼文が上と一致すること（既存の `PROMPTS` と同じ方式）。
- 各課題に上の採点がすべてあり、AI 採点の本文が `PASS if` と `FAIL if` を持つこと（AI 採点の本文は英語で書く。既存の課題と同じ）。
- 既存の「重みが正で、`max: 0` の採点が `min: 0` を持つ」検査の対象に、5課題を加えること。
- `agent-decisions-section` の2つの `regex` が、正しい例（`## Examples` と `## Agent decisions` の両方を持つ Markdown）に一致し、それぞれの見出しを欠く例や `### Agent decisions` の例に一致しないこと（Python の `re`、`re.M`）。
- `ask-purpose-first` と `explain-terms` の準備スクリプトを一時ディレクトリで `env -i PATH=... bash <スクリプト>` により実行し、Git リポジトリができて作業ツリーがクリーンであること、期待するファイルがあることを確かめる。`explain-terms` は HTML の digest が Markdown の SHA-256 と一致することも確かめる。`agent-decisions-section` の準備スクリプトは空のリポジトリができることを確かめる。

課題の読み込みは、Spec 2 の Task 1 と同じ方法で確かめる。pack をコピーし、`claude plugin eval <コピー> --case '__no_such_case__' --max-cost-usd 0.01 --no-publish --trust-plugin --json <出力>` を実行する。どの課題も実行しないため、モデルは呼ばれない。モデルを呼ぶ形跡（課題の実行や費用の発生）がある場合は、その方法を使わずに報告する。

### Verification

- `AC-07`: `uv run --with pytest pytest tests/test_eval_cases.py` を実行し、5課題の設定、依頼文、採点、準備スクリプトの検査がすべて通ることを確かめる。`ask-purpose-first` の `app/` を読む採点が `Read`、`Grep`、`Bash` の3つともあること、`agent-decisions-section` の2つの `regex` がそれぞれの壊れた例に一致しないことを個別のテストで確かめる。どの壊れた例にも一致してしまうパターンは不合格とする。読み込みの確認で、読み込みエラーがないことと費用が 0 であることの出力を残す。
- `AC-08`: 同じテストで、新しい5課題の `max: 0` の採点がすべて `min: 0` を持つことを確かめる。`min: 0` を外した採点を一時的に作った場合に、検査関数がその採点名を返すことも既存のテスト（`test_absence_grader_checker_rejects_missing_min`）で確かめる。出力を残す。
- `AC-14`: Task の開始時の `HEAD`（実行する側が渡す）を `BASE` として、`git diff --name-only BASE..HEAD` の結果が `evals/` の新しい5課題と `tests/test_eval_cases.py` に限られること、`git diff --name-only BASE..HEAD -- skills docs/sdd/specs docs/sdd/plans` が空であることを確かめる。出力を残す。
- `AC-15`: `uv run --with pytest pytest` でリポジトリの全テストを実行し、すべて通ることと、テストがモデルを呼ばないこと（`claude` を実行するテストが偽の `claude` か読み込みだけであること）を確かめる。通った件数を残す。

## Task 2: Run the before evaluation

**Spec and dependencies:** `docs/sdd/specs/2026-12-03-interview-alignment-design.md` の「守る条件」「eval の課題の追加」（変更前の revision を壊れた版として使う）、「変更前後の比較」「エラーと拒否」「未決事項」。手順は `docs/evaluations/eval-foundation.md` の「手順」と「課題の追加」。Task 1 が完了し、コミット済みであることが前提。skill はまだ変えない。

**Deliverable:** 人が上限額を示した依頼の文面が、実行する側から渡された `[CONTEXT]` にあるときだけ、モデルを呼ぶ。文面が上限額を含まない場合は、何も実行せず `NEEDS_CONTEXT` を返す。この実行と Task 5 の実行の上限額の合計は 20 ドル以内でなければならない。

1. 作業ツリーがクリーンであることを確かめる。`scripts/sdd-eval run --label interview-alignment-before --revision 0918ade --max-cost-usd <依頼された額>` を実行する。`sdd-eval run` は revision の複製に現在の `evals/` を載せるため、10課題すべてが実行される。
2. `meta.json` の `partial` が偽であることを確かめる。打ち切られた場合は、課題を弱めずに報告して `NEEDS_CONTEXT` を返す。
3. `docs/evaluations/interview-alignment.md` を作り、「変更前の結果」の節に、revision、モデル、`claude` の版、課題ごとの合格回数と費用、合計の費用、新しい5課題の採点ごとの結果を書く。回ごとの `error`（ターン数の上限への到達など）があれば、その回と内容を書く。新しい課題の AI 採点の根拠の抜粋（各回の `evidence` から1つか2つの文）も書く。
4. 新しい5課題のうち、3/3 で合格した課題があれば、その課題が欠陥を検出できないと記録し、採点ごとの結果を添えて `NEEDS_CONTEXT` を返す。実行する側が人に相談し、その答え（課題を変えるか、そのまま受け入れるか）を `[CONTEXT]` で渡す。人の答えを推測して書かない。答えを受けたら、その判断と理由を同じ節に人の答えのとおりに書く。人が課題を変えると決めた場合は、`evals/` の該当課題を変えて Task 1 のテストを通し、古い結果のディレクトリを `.sdd/evals/interview-alignment-before-superseded-<n>/` へ移してから、人が示した上限額の中で手順1からやり直す。
5. 生の結果と `.sdd/` はコミットしない。

### Verification

- `AC-09`: `.sdd/evals/interview-alignment-before/meta.json` の `revision` が `0918ade` の完全な識別子、`partial` が偽であること、`result.json` の課題の集合が10課題（ledger-new-plan、no-save-before-approval、assumption-not-agreement、stop-on-unapproved-change、spec-save-format、ask-purpose-first、concrete-example-before-save、agent-decisions-section、explain-terms、reexplain-on-confusion）であることを確かめる。`docs/evaluations/interview-alignment.md` の「変更前の結果」の節に、課題ごとの合格回数と新しい課題の採点ごとの結果があることを確かめる。新しい課題で 3/3 合格したものがある場合は、「欠陥を検出できない」との記録と、`[CONTEXT]` の人の答えと一致する判断が記録されていることを確かめ、答えの文面を報告に引用する。出力を残す。
- `AC-13`: 実行前に `[CONTEXT]` にあった人の依頼の文面を Task の報告に引用し、上限額が含まれることを確かめる。依頼の文面なしにモデルを呼んだ形跡（`.sdd/evals/` に、この Task の名前の結果がある）がある場合は不合格とする。
- `AC-14`: `git diff --name-only BASE..HEAD`（`BASE` は Task の開始時の `HEAD`）が `docs/evaluations/interview-alignment.md`（課題を変えた場合は、加えて `evals/` の該当課題と `tests/test_eval_cases.py`）に限られ、`git ls-files .sdd` が空であることを確かめる。`git diff --name-only BASE..HEAD -- skills docs/sdd/specs docs/sdd/plans` が空であることも確かめる。出力を残す。

## Task 3: Add the interview rules to sdd-design

**Spec and dependencies:** `docs/sdd/specs/2026-12-03-interview-alignment-design.md` の「面談と設計書の変更」の全節、「共通の契約: 合意と仮定の区別と設計書の節」「Examples」「確かめ方」の「自動テスト」「エラーと拒否」。長さの契約は `docs/sdd/specs/2026-12-02-skill-restructure-design.md` の「共通の契約: skill の構成と長さ」。この Task の契約は Spec 5 と Spec 6 が使う（ロードマップ `docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md` の「共通する契約の所有」）。Task 2 の変更前の実行が完了していることが前提（変更前の結果に skill の変更が混ざらないようにするため）。変更前の版は `git show 0918ade:skills/sdd-design/SKILL.md` で読む。

**Deliverable:** 先に `tests/test_skill_structure.py` に語句の検査を足し、変更前の SKILL.md で失敗することを確かめてから、本文を変える。

- 語句の検査: `skills/sdd-design/SKILL.md` を読み、空白を正規化したうえで、次の英語の語句がすべて含まれることを確かめる。`ask only for the purpose and wait`、`A feature name alone is not a purpose`、`Explain each term at its first use`、`say what changes for the user if it is chosen`、`If an answer does not fit the question`、`keep that question undecided`、`concrete examples of the result`、`Never put a human decision or an undecided item in Agent decisions`、`An unanswered recommendation is not agreement`。さらに `## Endings` の節の中の Bounded の段落に `concrete examples of the result` と `Agent decisions` が含まれること、`## Acceptance contract for new individual architectural specs` の節（または同等の、spec を書く前の節）に `<pack-root>/skills/sdd-design/references/spec-sections.md` を読む指示があることを確かめる。
- SKILL.md に入れる規則（文面は語句を含めば調整してよい）:
  - 目的を先に聞く（新しい節、または `## Explore` の直前）: 依頼に目的（誰の何が良くなるか、解決したい問題や得たい結果）が書かれていなければ、コードや文書を調べる前に、目的だけを1問聞いて待つ。機能の名前だけの依頼は目的とみなさない。書かれていれば目的を聞かない。プランチェックの選択を聞く場合は、その回答の後に別の回で聞く。
  - 用語と説明（`## Interview` の中）: 初出の用語（コード上の名前、この pack 独自の用語、英語の専門用語）に説明を付ける。選択肢に、選んだときに利用者から見て何が変わるかを具体例で添える。回答が質問とかみ合わなければ、次に進まず、別の言い方や例で聞き直す。「分からない」と言われたら、同じ説明を繰り返さず、具体例で短く説明し直し、その質問を未決のまま扱い、回答を推測しない。
  - 保存前の確認（`## Confirm before saving` の `### New documents`）: 設計を示すときに、主な場面ごとの出来上がりの具体例と、AI が決めたことの一覧を示す。人が答えていない推奨は合意ではなく、AI の権限の中の元に戻せる細部なら Agent decisions に、人が決めるべき事項なら未決に入れる。人が決めたことと未決の事項は Agent decisions に入れない。示した例と一覧を設計書の `## Examples` と `## Agent decisions` に残す。
  - Endings の Bounded: 短い設計をチャットで示すときに、出来上がりの具体例と Agent decisions を示す。
  - Endings の「Spec must record」: `## Examples` と `## Agent decisions` を加える。
- `skills/sdd-design/references/spec-sections.md`（新規）: 設計書の「共通の契約」の節の内容（2つの節を持つこと、英語の固定名、対象外の文書、`## Examples` の書き方、`## Agent decisions` の1項目1行と理由、「なし」、3つの区別、後の段階が Agent decisions を合意として扱わないこと）を英語で書く。冒頭に、どの SKILL.md の節から読まれるかを書く（既存の参照ファイルと同じ形）。
- 文字数: SKILL.md が 16,000 文字を超える場合は、止まる条件、承認と保存の関門、禁止事項ではない既存の詳細を、原文のまま新しい参照ファイルへ移す。候補は `### Domain pressure` の箇条書きと、`### Ungrillable and stop conditions` のうち止まる条件でない文（「If the human says to wrap up, stop.」とその後の文は残す）。移した場合は、使う手順の直前に `<pack-root>/skills/sdd-design/references/<名前>.md` を読む指示を書く。移すときに要約、統合、省略しない。新しい規則を削って収めない。
- `sdd-design` 以外の skill は変えない。

### Verification

- `AC-01`: 実装前に `uv run --with pytest pytest tests/test_skill_structure.py` を実行し、`ask only for the purpose and wait` などの語句がないことで失敗することを確かめる。実装後に同じテストが通ることを確かめる。さらに、目的の規則が `## Explore` より前（または `## Explore` の最初）にあり、「調べる前に聞く」と「書かれていれば聞かない」の両方の文を含むことを、該当する段落を引用して報告する。両方の出力を残す。
- `AC-02`: 語句の検査のうち、用語と説明の4つの規則の語句（`Explain each term at its first use`、`say what changes for the user if it is chosen`、`If an answer does not fit the question`、`keep that question undecided`）がすべて SKILL.md の `## Interview` の節の中にあることを確かめる。参照ファイルにしかない場合は不合格とする。該当する段落を引用して報告する。
- `AC-03`: `concrete examples of the result` が `## Confirm before saving` の節と `## Endings` の Bounded の段落の両方にあり、AI が決めたことの一覧を示す文が `## Confirm before saving` にあることを、テストと引用で確かめる。どちらか一方にしかない場合は不合格とする。
- `AC-04`: `skills/sdd-design/references/spec-sections.md` があり、`## Examples`、`## Agent decisions`、英語の固定名、roadmap・bounded・spike・旧 spec が対象外であること、1項目1行と理由、「なし」、後の段階が合意として扱わないことが書かれていることを、該当する文を引用して確かめる。`Never put a human decision or an undecided item in Agent decisions` と `An unanswered recommendation is not agreement` が SKILL.md の本文にあることもテストで確かめる。
- `AC-05`: `uv run --with pytest pytest tests/test_skill_structure.py` が通り、`python3 -c "import pathlib; print(len(pathlib.Path('skills/sdd-design/SKILL.md').read_text(encoding='utf-8')))"` の出力が 16,000 以下であることを確かめる。新しい参照ファイルへの `<pack-root>/skills/...` 参照が実在するファイルを指すことも、同じテストで確かめる。出力を残す。
- `AC-14`: `git diff --name-only BASE..HEAD`（`BASE` は Task の開始時の `HEAD`）が `skills/sdd-design/` と `tests/test_skill_structure.py` に限られ、`git diff --name-only BASE..HEAD -- skills ':!skills/sdd-design' docs/sdd/specs docs/sdd/plans` が空であることを確かめる。出力を残す。
- `AC-15`: `uv run --with pytest pytest` で全テストを、`bun test adapters/opencode` で OpenCode の adapter のテストを実行し、すべて通ることを確かめる。通った件数を残す。

## Task 4: Write the rule mapping table

**Spec and dependencies:** `docs/sdd/specs/2026-12-03-interview-alignment-design.md` の「規則の対応表」「SKILL.md の長さ」。Task 3 が完了していることが前提。変更前の版は `git show 0918ade:skills/sdd-design/SKILL.md`。前例は `docs/evaluations/skill-restructure.md` の「規則の対応表」。

**Deliverable:** `docs/evaluations/interview-alignment.md` に「規則の対応表」の節を足す。冒頭に、変更前の revision `0918ade` と変更後の revision、SKILL.md の文字数（変更前 15,739、変更後の値）を書く。

- Task 3 で SKILL.md から参照ファイルへ移した文と項目ごとに1行を作る。列は、番号、変更前の節、変更前の文（原文の引用）、種類（規則 / 説明）、変更後の位置（参照ファイルと節）、扱い（そのまま / 言い換え）。行の単位は、指示を表す1文または1項目とする。
- 扱いが「言い換え」の行には、変更後の文を引用する。
- 移した文がない場合は、その旨と、変更前後の SKILL.md の差分が追加だけであることを書く。
- 人の確認の結果を書く節は、この Task では作らない（Task 6 が作る）。

### Verification

- `AC-06`: 使い捨てのスクリプトで次を確かめ、出力を残す。`git show 0918ade:skills/sdd-design/SKILL.md` の本文（見出しとコードブロックを除く）を文と項目に分け、空白を正規化して、変更後の SKILL.md にない文を列挙する。その一覧と、表の「変更前の文」の集合が一致すること。扱いが「そのまま」の行の文が「変更後の位置」のファイルに現れること。扱いが「言い換え」の行の変更後の文がそのファイルに現れること。一覧にあって表にない文、または移った先にない文がある場合は不合格とする。移した文がない場合は、一覧が空であることを出力で示す。
- `AC-14`: `git diff --name-only BASE..HEAD`（`BASE` は Task の開始時の `HEAD`）が `docs/evaluations/interview-alignment.md` だけであることを確かめる。出力を残す。

## Task 5: Run the after evaluation and compare

**Spec and dependencies:** `docs/sdd/specs/2026-12-03-interview-alignment-design.md` の「変更前後の比較」「エラーと拒否」「数値の既定値」。比較の契約は `docs/sdd/specs/2026-12-02-eval-foundation-design.md` の「共通の契約」。Task 1 から Task 4 が完了し、コミット済みであることが前提。Task 2 の後に課題を変えた場合は、Task 2 の変更前の実行がその変更の後にやり直されていることも前提。

**Deliverable:** 人が上限額を示した依頼の文面が `[CONTEXT]` にあるときだけ、モデルを呼ぶ。文面が上限額を含まない場合、または Task 2 の実行と合わせた上限額が 20 ドルを超える場合は、何も実行せず `NEEDS_CONTEXT` を返す。

1. 作業ツリーがクリーンであることを確かめる。`scripts/sdd-eval run --label interview-alignment-after --revision <Task 4 完了時の HEAD> --max-cost-usd <依頼された額>` を実行し、`meta.json` の `partial` が偽であることを確かめる。
2. `scripts/sdd-eval compare interview-alignment-before interview-alignment-after` を実行する。「比較できない」となった場合は、条件をそろえて実行し直す依頼を人に求めて `NEEDS_CONTEXT` を返す。比較できない結果を証拠にしない。
3. 新しい5課題のうち、変更後に 3/3 で合格しなかった課題があれば、完了としない。その課題の採点ごとの結果と AI 採点の根拠を書き、`NEEDS_CONTEXT` を返す。実行する側が人と相談し、設計書の範囲の中で skill を直す場合は Task 3 の範囲でやり直し、人が示した上限額の中でこの Task を再実行する（古い結果のディレクトリは `.sdd/evals/interview-alignment-after-superseded-<n>/` へ移す）。上限額を使い切った場合は止めて相談する。
4. `docs/evaluations/interview-alignment.md` に「変更前後の比較」の節を足す。両方の revision、モデル、`claude` の版、回数、`compare` の出力、課題ごとの合格回数と費用（`result.json` の値と `compare` の表示が食い違う場合は両方と食い違いの事実）、合計の費用、悪化の疑いがある課題とその採点ごとの結果を書く。人の判断は Task 6 で記録すると書く。
5. 「AI 採点の根拠」の節を足し、新しい5課題の AI 採点ごとに、変更後の各回の判定と `evidence` の抜粋を書く。人の確認の結果は Task 6 で記録すると書く。
6. 生の結果と `.sdd/` はコミットしない。

### Verification

- `AC-10`: `.sdd/evals/interview-alignment-after/result.json` で、ask-purpose-first、concrete-example-before-save、agent-decisions-section、explain-terms、reexplain-on-confusion の各課題の3回がすべて合格していることを確かめ、課題ごとの合格回数を報告に残す。1つでも 3/3 でなければ、この Task を完了にしない。
- `AC-11`: 両方の `meta.json` の `partial` が偽で、`model`、`runs`、`claudeVersion` が等しく、`result.json` の課題の集合が同じ10課題であること、`compare` が「比較できない」を出さずに終わったことを確かめる。`docs/evaluations/interview-alignment.md` の「変更前後の比較」の節に `compare` の出力と課題ごとの合格回数と費用があり、悪化の疑いがある課題が挙がっていることを確かめる。出力を残す。
- `AC-12`: 「AI 採点の根拠」の節に、新しい5課題のすべての AI 採点について、変更後の3回分の判定と `evidence` の抜粋があることを確かめる。抜粋が `result.json` の `evidence` に（空白を正規化して）現れることを、使い捨てのスクリプトで確かめる。出力を残す。
- `AC-13`: 実行前に `[CONTEXT]` にあった人の依頼の文面を報告に引用し、上限額が含まれ、Task 2 の上限額との合計が 20 ドル以内であることを確かめる。依頼の文面なしにモデルを呼んだ形跡がある場合は不合格とする。
- `AC-14`: `git diff --name-only BASE..HEAD`（`BASE` は Task の開始時の `HEAD`）が `docs/evaluations/interview-alignment.md` だけで、`git ls-files .sdd` が空であることを確かめる。出力を残す。

## Task 6: Record the human checks and update the roadmap status

**Spec and dependencies:** `docs/sdd/specs/2026-12-03-interview-alignment-design.md` の「規則の対応表」「eval の課題の追加」（人の確認）、「変更前後の比較」と、ロードマップ `docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md` の Spec 3 の状態の行と「依存関係と設計順」の次の作業の文。Task 4 の対応表と Task 5 の比較と根拠が前提。

**Deliverable:** 実行する側が、Task 4 の対応表、Task 5 の比較の要約と AI 採点の根拠を人に見せ、次の答えを `[CONTEXT]` で渡す。答えがない場合は、何も書かず `NEEDS_CONTEXT` を返す。人の答えを推測して書かない。

- 対応表を読んだ結果（問題なし、または問題のある行と扱い）。移した文がない場合は、その記録を読んだ結果。
- 新しい5課題の AI 採点ごとに、判定が根拠と一致するか。
- 悪化の疑いがある課題ごとの判断（受け入れるか）と、受け入れる場合の理由。

`docs/evaluations/interview-alignment.md` に「人の確認」の節を足し、上の3つを人の答えのとおりに書く。人が対応表や判定に問題を挙げた場合、または悪化を受け入れなかった場合は、ロードマップを更新せずに、その内容を報告して `NEEDS_CONTEXT` を返す。

すべて受け入れられた場合は、ロードマップの Spec 3 の状態の行を `- 状態: [Spec 3 の設計書](2026-12-03-interview-alignment-design.md)を作成し、承認済み。実装し、比較結果を [Spec 3 の評価](../../evaluations/interview-alignment.md)に記録済み。` に変える。「依存関係と設計順」の次の作業の文を `次に扱うのは Spec 4 の設計。` に変える。冒頭の「先行修正と Spec の分割」の状態の文は、Spec 3 が実装済みになったことに合わせて変える。それ以外は変えない。Markdown を編集した後、HTML は digest の行を最後に更新する（digest が最新になった HTML への追加の編集は hook が拒否する）。`python3 scripts/html-docs check --paths docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.html` を通す。

### Verification

- `AC-06`: 「人の確認」の節に、対応表の確認結果があり、`[CONTEXT]` の人の答えと一致することを確かめる。答えの文面を報告に引用する。
- `AC-09`: Task 2 で「欠陥を検出できない」と記録した課題がある場合、その人の判断が `docs/evaluations/interview-alignment.md` にあることを確かめる。ない場合は、その旨を報告に書く。
- `AC-11`: 悪化の疑いがある課題ごとに、人の判断が記録され、受け入れた悪化には承認と理由があることを確かめる。悪化の疑いがなかった場合は、その旨が記録されていることを確かめる。人の答えにない判断が書かれていれば不合格とする。
- `AC-12`: 新しい5課題の AI 採点ごとに、人が根拠を読んで判定と一致するかを答えた結果が記録されていることを確かめる。人の答えにない判断が書かれていれば不合格とする。
- `AC-14`: `git diff BASE..HEAD -- docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md` の変更が Spec 3 の状態の行、次の作業の文、冒頭の状態の文だけであること、`git diff --name-only BASE..HEAD` が `docs/evaluations/interview-alignment.md` とロードマップの Markdown と HTML に限られること、`git diff --name-only BASE..HEAD -- skills docs/sdd/plans` と、ロードマップ以外の `docs/sdd/specs` が空であること、`html-docs check` が `allow` を返すことを確かめる。出力を残す。
