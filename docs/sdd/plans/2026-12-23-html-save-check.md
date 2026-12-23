# HTML Save Check (Spec 3d) Implementation Plan

**Goal:** Claude Code で、検査に落ちる HTML の保存を保存前に止め、指紋と見出しの `id` を `html-docs prepare` で渡せるようにし、全11課題の評価で効果を確かめる。

**Architecture:** `scripts/sddlib/html_docs.py` に `prepare` を足し、見出しの `id` は `html_policy.py` の既存の関数で求める。`adapters/claude/html_docs_hook.py` の `PreToolUse` は、今の編集順の判断が通った後に、保存後の内容を組み立てて `validate_html` で検査する。内容の組み立ては `plan_check_hook.py` の既存の処理を共通のモジュールへ移して使う。

**Tech Stack:** Python 3.11+、pytest（`uv run --with pytest pytest`）、Bun（`bun test adapters/opencode`）、Markdown、Claude Code `2.1.331` の `claude plugin eval` と `scripts/sdd-eval`（`SDD_EVAL_CLAUDE_BIN`）。

**Spec:** `docs/sdd/specs/2026-12-23-html-save-check-design.md`

## Global Constraints

- 検査に通った HTML だけの編集を拒否する今のガードは緩めない。
- 編集の順序は `docs/adr/0003-html-edit-order-and-freshness-gate.md` に従い、変えない。
- 対象外: HTML の自動作成と、読みやすさの規則（Spec 4）。
- 対象外: OpenCode と Cursor の hook の変更。
- 対象外: シェルのコマンドによる HTML の書き換えを実行時に止めること。
- 対象外: 検査の規則、コミット前の検査、評価課題の依頼文、採点、ターン上限の変更。
- 対象外: 承認済みの spec と plan の書き換え。
- 指紋を最新にする保存だけを検査する。指紋が今の Markdown と一致しない保存は、検査せずに今と同じく通す。
- hook は通す場合に「許可」とは答えない。人への通常の権限の確認は今のまま残る。
- 保存後の検査（`PostToolUse`）は今のまま残す。
- 見出しの `id` は、検査と同じ関数で求める。別の実装を持たない。
- `docs/sdd/assets/sdd.css` がすでにあれば、内容が違っても変えない。
- 保存前の検査そのものが失敗した場合は、HTML の保存を拒否し、原因と `html-docs doctor` を案内する。Markdown の編集は止めない。
- `skills/*/SKILL.md` は 16,000 文字以下。
- モデルを呼ぶ評価は、人が上限額を示して頼んだときだけ行う。設計書の承認も plan の承認も、その依頼にならない。依頼がない場合や評価の環境がない場合は未完了として止め、自動テストで代えない。
- 採点を緩める、ターン上限を上げる、課題を外す、のいずれかで合格させない。
- 各課題3回、同時実行数1、評価モデル `claude-sonnet-5-5`、Claude Code `2.1.331`、AI 採点は CLI の既定、1回あたり300秒。全回で `--keep-temp` を使う。
- 利用枠の上限で止まった回と、費用の上限で AI 採点が飛んだ回は未測定とし、その課題だけを別のラベルで1回ずつ実行し直して差し替える。ターン上限とその他の実行エラーは、不合格の1回に数える。
- Spec 3d の合格: `spec-save-format`、`agent-decisions-section`、`save-open-item-after-ask` がそれぞれ3回のうち2回以上合格し、この9回に、HTML だけの直しの拒否による行き詰まり、見出しの `id` の不一致の直し、指紋の計算か `sdd.css` のコピーの権限での拒否、のどれかを原因とする不合格がない。
- 全11課題がそれぞれ 2/3 以上なら、Spec 3、3a、3b、3c も完了として記録する。届かなければ未達のまま残す。
- Spec 3d の合格の条件に届かない場合は、原因が設計書の範囲にあれば1回だけ直し、全11課題をもう1回評価する。2回目も届かなければ、未達として記録して終える。

## File Structure

- `scripts/sddlib/html_docs.py`: `prepare` と、見出しの一覧を返す関数を足す（Task 1）。`main` のコマンドの一覧と usage も直す。
- `scripts/sddlib/html_policy.py`: 変えない。`_source_headings`、`_slugify`、`parse_digest_metadata`、`validate_html`、`SHARED_CSS` を使う。このファイルは検査規則の版の識別に使われるため、公開用の関数は `html_docs.py` 側に置く。
- `scripts/sddlib/pack.py`: `pack_root()` で pack の `assets/sdd.css` を探す。変えない。
- `adapters/_claude_edits.py`（新規）: `plan_check_hook.py` の `Undetermined`、`_apply_edit`、`_candidate` を移す（Task 2）。
- `adapters/claude/plan_check_hook.py`: 移した処理を読み込む。動作は変えない（Task 2）。
- `adapters/claude/html_docs_hook.py`: 保存前の検査を足す（Task 2）。
- `tests/test_html_docs.py`: `prepare` のテスト（Task 1）。
- `tests/test_claude_adapters.py`、`tests/test_host_adapters.py`: 保存前の検査のテスト（Task 2）。`test_html_guard_allows_first_companion_write_without_approving_it` は内容なしの `Write` を通す前提なので、検査に通る内容を渡す形に直す。
- `skills/sdd-design/references/target-companions.md`、`skills/sdd-plan/SKILL.md`、`README.md`、`tests/test_skill_structure.py`: 手順と説明（Task 3）。
- `docs/evaluations/interview-alignment.md`: 「Spec 3d の評価」の節（Task 4、5、6）。
- `docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md` と HTML: 結果の状態（Task 6）。
- `.sdd/evals/interview-alignment-3d-after/`、`.sdd/evals/interview-alignment-3d-after-new/`、`.sdd/evals/interview-alignment-3d-after-rerun-<番号>/`、`.sdd/evals/case-names-check-3d.txt`: 評価の結果と記録。コミットしない。
- 比べる相手: `.sdd/evals/interview-alignment-3c-after/`（10課題）と `.sdd/evals/interview-alignment-3c-after-new/`（1課題）。revision `732654a2ce3ab9e28536151ee8d6e547d5ad8861`、Claude Code `2.1.331`。人の PC だけにある。

## Task 1: Add html-docs prepare

**Spec and dependencies:** `docs/sdd/specs/2026-12-23-html-save-check-design.md` の「指紋と id を出すコマンド」。前提なし。

**Deliverable:** `python3 <pack-root>/scripts/html-docs prepare <target>.md` を、利用側のリポジトリのルートで実行できる。引数は対象文書の Markdown のパス1つだけとする。

- 標準出力は、ほかのコマンドと同じ1つの JSON にする。`decision`、`message`、`paths`、`expected_digests` に加え、次を含める。
  - `companion`: 対になる HTML の相対パス。
  - `meta`: `<meta name="sdd-source-digest" content="sha256:...">` の完全な文字列。
  - `headings`: `level`、`text`、`id` を持つ、文書順の一覧。1つの `used` の辞書で `_slugify` を順に呼び、`validate_html` と同じ番号付けにする。
  - `stylesheet`: パスと、今回置いたかどうか。
- 見出しの一覧は、hook からも呼べる関数（例: `expected_headings(markdown: str)`）として `html_docs.py` に置く。`html_policy.py` は変えない。
- `docs/sdd/assets/sdd.css` がなければ、親ディレクトリを作り、pack の `assets/sdd.css` をバイト単位で写す。既存のファイルを上書きしない作成方法（排他的な作成）を使う。リポジトリの外を指す symlink など、安全に置けない場合は、書かずに終了コード2で終わる。
- 対象の確認を、`sdd.css` を置く前に終える。対象文書でない、HTML のパスを渡した、Markdown がない、UTF-8 でない、引数が0個か2個以上の場合は、何も置かずに理由を返し、終了コード2で終わる。
- HTML と Markdown は作らず、変えない。

### Verification

- `AC-08`: `tests/test_html_docs.py` で、日本語、記号、インラインコードを含む見出し、同じ見出しの繰り返し、コードブロックの中の `#` を持つ Markdown に `prepare` を実行する。`companion`、`meta`、すべての見出しのレベル、文字、`id` を期待値と比べる。さらに、返った `meta` と `id` で書いた HTML が `validate` で `allow` になり、`id` を1つ変えると `heading-id` で落ちることを確かめる。`id` が検査の求める値と1つでも違えば不合格とする。テスト名と出力を残す。
- `AC-09`: 同じファイルで次を確かめる。`sdd.css` がなければ pack のものとバイト単位で一致するファイルが置かれる。内容を変えた `sdd.css` は、実行の前後でバイトが変わらない。HTML は作られず、既存の HTML と Markdown のバイトも変わらない。対象外の Markdown、HTML のパス、ない Markdown、引数の過不足は終了コード2で、`docs/sdd/assets/` が作られない。どれか1つでも違えば不合格とする。出力を残す。
- `AC-11`: `uv run --with pytest pytest` がすべて通ることを確かめ、件数を残す。
- `AC-12`: `git diff --name-only BASE..HEAD` が `scripts/sddlib/html_docs.py` と `tests/` だけであることを確かめる（`BASE` は Task の開始時の `HEAD`）。`html_policy.py` があれば不合格とする。

## Task 2: Check HTML before Claude Code saves it

**Spec and dependencies:** `docs/sdd/specs/2026-12-23-html-save-check-design.md` の「保存前の検査」「構成とデータの流れ」「エラーと拒否」「後の作業と共有する契約」。Task 1 の見出しの一覧を返す関数を使う。

**Deliverable:** `adapters/claude/html_docs_hook.py` の `PreToolUse` が、`Write`、`Edit`、`MultiEdit` による対象文書の HTML の保存を、次の順で判断する。

1. 今の `check_edit` の判断（初回作成の扱いを含む）。拒否なら、今と同じ理由で終わる。
2. 保存後の内容の組み立て。確定できなければ拒否し、`Write` で全体を書くよう案内する。
3. 指紋がない、重複している、または形式が正しくない場合は拒否する。
4. 指紋が今の Markdown と一致しない場合は、検査せずに今と同じ応答を返す。
5. 一致する場合は、`validate_html` の `file_contents` に保存後の HTML を渡して検査する。落ちたら拒否する。

- 5 の拒否の文には、`violations` のすべてのメッセージ、正しい指紋、`python3 <pack-root>/scripts/html-docs prepare <対象>.md` の実際のコマンドを含める。`<pack-root>` は実際のパスにする。見出しの違反（`heading-id`、`heading-structure`）がある場合は、求められる見出しの `id` の一覧も含める。Markdown を変えずに HTML を直して保存し直すことも書く。
- 3 の拒否の文にも、正しい指紋と `prepare` のコマンドを含める。
- 内容の組み立ては、`plan_check_hook.py` の `Undetermined`、`_apply_edit`、`_candidate` を `adapters/_claude_edits.py` に移して共有する。`plan_check_hook.py` の応答の文は変えない。
- 通す場合は、`permissionDecision` を返さない。
- 保存前の検査で例外が起きた場合は、HTML の保存を拒否し、原因と `html-docs doctor` を案内する。対象が Markdown だけの編集では、この検査を呼ばない。
- 対象文書でないファイル、`NotebookEdit`、`PostToolUse` の動作は変えない。
- hook はファイルを書かない。

### Verification

- `AC-01`: `tests/test_claude_adapters.py` で、`Write`、`Edit`、`MultiEdit` のそれぞれについて、保存後の指紋が今の Markdown と一致し、見出しの `id` を1つ間違えた HTML を hook に渡す。3つとも `permissionDecision` が `deny` になり、既存の HTML のバイトが変わらない（新規なら作られない）ことを確かめる。通る、または `PostToolUse` でだけ指摘する実装は不合格とする。出力を残す。
- `AC-02`: 見出しの `id` と viewport の2種類を同時に間違えた HTML の拒否の文に、`validate_html` の全メッセージ、正しい `sha256:` の値、求められる `id`、`html-docs prepare` のコマンドがあることを確かめる。最初の違反だけを返す実装は不合格とする。文を残す。
- `AC-03`: `AC-01` の拒否の後、Markdown のバイトを変えずに `id` を直した内容を渡すと拒否されないことを確かめる。その内容をファイルに書いて `html-docs check --paths` が `allow` になることも確かめる。出力を残す。
- `AC-04`: 検査に通る HTML を保存した状態で、別の検査に通る内容への `Write` と `Edit` が「HTML-only edit denied」で拒否されることを確かめる。通れば不合格とする。
- `AC-05`: Markdown を変えた後、指紋が古いままで検査に落ちる途中の `Edit` を2回通す。続けて指紋だけを最新にする `Edit` を、本文が未完成なら拒否し、完成していれば通すことを確かめる。途中の編集を拒否する実装と、最後の保存を検査しない実装は、どちらも不合格とする。出力を残す。
- `AC-06`: 指紋がない HTML、形式が正しくない指紋、重複した指紋、一致しない `old_string`、複数に一致する `old_string`、`content` のない `Write` が、すべて拒否されることを確かめる。最後の3つは `Write` で全体を書く案内があることも確かめる。出力を残す。
- `AC-07`: 検査の関数が例外を起こす状態で、HTML の保存が拒否され、文に原因と `html-docs doctor` があることを確かめる。同じ状態で Markdown の `Write` と `Edit` が拒否されないことも確かめる。出力を残す。
- `AC-11`: `uv run --with pytest pytest` と `bun test adapters/opencode` がすべて通り、通した応答に `permissionDecision` がないことを確かめる。件数を残す。
- `AC-12`: `git diff --name-only BASE..HEAD` が `adapters/_claude_edits.py`、`adapters/claude/html_docs_hook.py`、`adapters/claude/plan_check_hook.py`、`tests/` だけであることを確かめる。plan check の既存のテストの期待値を変えていないことを `git diff BASE..HEAD -- tests` で確かめる。出力を残す。

## Task 3: Teach the skills to use prepare

**Spec and dependencies:** `docs/sdd/specs/2026-12-23-html-save-check-design.md` の「skill の指示」。Task 1 と Task 2 の動作に合わせる。

**Deliverable:** skill の文は英語で書く。

- `skills/sdd-design/references/target-companions.md` の「After a successful Canonical Markdown edit」の手順1を、`python3 <pack-root>/scripts/html-docs prepare <target>.md` を単独のコマンドとして実行し、出力の `meta` 要素と見出しの `id` をそのまま使う手順に変える。ほかのコマンドとつなげないこと、`sdd.css` がなければこのコマンドが置くことも書く。指紋の `meta` 要素の書式の説明は残す。
- 同じファイルに、次の2点を足す。
  - 保存が拒否されたら、返された間違いをすべて直して HTML を保存し直し、Markdown は変えない。
  - 指紋を最新にする保存は、HTML 全体が完成した状態で行う。何回かに分けて直す場合は、指紋の更新を最後にする。
- `skills/sdd-plan/SKILL.md` の「Agent-authored HTML and commit」も、`prepare` を単独で実行し、その `meta` 要素と `id` を使う手順にそろえる。
- `README.md` に、`prepare` の使い方と出力、Claude Code の保存前の検査を足す。OpenCode と Cursor には保存前の検査がないことも書く。「Artifact Contract」の `sdd.css` を写す説明は、`prepare` でも置けることに合わせる。
- `skills/sdd-design/SKILL.md` は変えない（15,978 文字で、上限まで22文字しかない）。
- `tests/test_skill_structure.py` に、上の規則の語句を確かめるテストを足す。

### Verification

- `AC-10`: 新しいテストが、`target-companions.md` の `prepare` のコマンド、単独で実行する指示、Markdown を変えずに HTML を直す指示、指紋の更新を最後にする指示と、`skills/sdd-plan/SKILL.md` の `prepare` を単独で使う指示を確かめる。どれか1つの文を一時的に消すと失敗し、戻すと通ることを確かめる。出力を残す。
- `AC-11`: `uv run --with pytest pytest` と `bun test adapters/opencode` がすべて通り、`wc -m skills/*/SKILL.md` のすべてが 16,000 以下であることを確かめる。件数と文字数を残す。
- `AC-12`: この plan の基点（Task 1 の開始時の `HEAD`）から `HEAD` までで、`git diff --name-only <基点>..HEAD -- adapters/opencode adapters/cursor adapters/herness scripts/sddlib/html_policy.py scripts/sdd-html-pre-commit evals docs/sdd` が空であることを確かめる。1つでも出れば不合格とする。出力を残す。

## Task 4: Run the first evaluation

**Spec and dependencies:** `docs/sdd/specs/2026-12-23-html-save-check-design.md` の「モデルを呼ぶ評価」「合格の条件」「エラーと拒否」。比較の契約は `docs/sdd/specs/2026-12-02-eval-foundation-design.md` の「共通の契約」。Task 1 から Task 3 が完了し、コミット済みであることが前提。評価する revision は Task 3 完了時の `HEAD`。

この Task は、比べる相手の結果が残る人の PC で行う。比べる相手の2つのディレクトリか `2.1.331` の実行ファイルがない環境では、何も実行せず `NEEDS_CONTEXT` を返す。前回の結果を実行し直したり、別の版で代えたりしない。

**Deliverable:** 人が上限額を示した依頼の文面が `[CONTEXT]` にあるときだけ、モデルを呼ぶ。依頼は、この plan の実行として出されたものに限る。10課題の実行と `save-open-item-after-ask` の実行のそれぞれに額が必要で、1つの文面で両方を示してもよい。自動で再実行しない。

1. 作業ツリーがクリーンで、`interview-alignment-3d-after` と `interview-alignment-3d-after-new` がまだないことを確かめる。`2.1.331` の実行ファイルを、既定の `claude` を入れ替えずに `SDD_EVAL_CLAUDE_BIN` で指定する。
2. 次の2つのコマンドを、先に `--dry-run` を付けて実行する。課題の組が、比べる相手の `result.json` の課題の組と一致することを使い捨てのスクリプトで確かめる。コマンド、出力、判定を `.sdd/evals/case-names-check-3d.txt` に残す。一致しなければ `NEEDS_CONTEXT` を返す。
3. 1つめが終わってから2つめを実行する。終了コードと出力を各結果のディレクトリの `eval-run.log` と `eval-run.exit` に残す。`partial` が真なら止めて相談する。

   ```text
   scripts/sdd-eval run --label interview-alignment-3d-after --revision <revision> --case-name agent-decisions-section --case-name ask-purpose-first --case-name assumption-not-agreement --case-name concrete-example-before-save --case-name explain-terms --case-name ledger-new-plan --case-name no-save-before-approval --case-name reexplain-on-confusion --case-name spec-save-format --case-name stop-on-unapproved-change --max-cost-usd <依頼された額> --keep-temp
   scripts/sdd-eval run --label interview-alignment-3d-after-new --revision <revision> --case-name save-open-item-after-ask --max-cost-usd <依頼された額> --keep-temp
   ```

4. 全回を合格、不合格、未測定に分ける。未測定は、利用枠の上限で止まった回と、AI 採点が「skipped: cost ceiling」の回に限る。
5. 未測定の回は、額を示した人の依頼を受けてから、同じ revision で `--label interview-alignment-3d-after-rerun-<番号> --case-name <課題> --runs 1` を付けて1回ずつ実行し直す。依頼がなければ `NEEDS_CONTEXT` を返す。差し替えの対応を記録する。
6. 全回の `tracePath` の操作記録を `<結果のディレクトリ>/evidence/<課題>/run-<n>/trace.jsonl` にコピーし、元とバイト単位で一致することを確かめる。設計書を保存する3課題は、保存された Markdown と HTML もコピーする。保持された作業場所の中では何も実行しない。
7. `scripts/sdd-eval compare interview-alignment-3c-after interview-alignment-3d-after` と `scripts/sdd-eval compare interview-alignment-3c-after-new interview-alignment-3d-after-new` を実行し、出力と終了コードを残す。「比較できない」なら `NEEDS_CONTEXT` を返し、`scripts/` は変えない。
8. 不合格と未測定の回ごとに、操作記録から原因を特定する。設計書を保存する3課題の全回について、次も数える。`prepare` を単独で実行したか、保存前の検査で拒否された回数、拒否の後に Markdown を変えずに直せたか、「合格の条件」の3つの原因の有無。
9. `docs/evaluations/interview-alignment.md` に「Spec 3d の評価」の節と「初回の評価」の小節を足し、次を書いてこの1ファイルだけをコミットする。依頼の文面、revision、条件、コマンド、記録額、課題ごとの合格・不合格・未測定と差し替え、2組の `compare` の出力、手順8の記録、AI 採点の判定と根拠の抜粋、Spec 3d の合格と全11課題の条件の判定。
10. Spec 3d の合格の条件に届かない場合は、原因の要約を報告し、`NEEDS_CONTEXT` を返して Task 5 の判断を人に求める。

### Verification

- `AC-13`: 実行ごとに、額を示した人の依頼の文面を報告に引用し、`--max-cost-usd` がその額以下であることを確かめる。依頼のない実行があれば不合格とする。`case-names-check-3d.txt` の時刻が `meta.json` の `startedAt` より前で、2つの判定が一致であることも確かめる。
- `AC-14`: 使い捨てのスクリプトで、2つの `meta.json` の `partial` が偽、`model`、`claudeVersion`、`runs`、revision が指定どおりであることと、操作記録が30件と3件あり元と一致することを確かめる。2組の `compare` に「比較できない」がなく、評価文書の要約が出力と一致することも確かめる。出力を残す。
- `AC-15`: 使い捨てのスクリプトで、差し替え後の合格回数を `result.json` から計算し、3課題がそれぞれ2回以上かを判定する。9回の不合格の原因を操作記録と照らし、3つの原因が0件かを確かめる。ターン上限の回を合格や未測定に数えた場合や、3つの原因の不合格があるのに合格とした場合は不合格とする。届かなかった場合は、届かなかったと正しく記録されていることを確かめ、Task 5 に進む。
- `AC-16`: 不合格と未測定の回のすべてに原因の記録があり、差し替えの対応が `interview-alignment-3d-after-rerun-<番号>` の `meta.json` と一致することを、手順4の一覧と照らして確かめる。悪化の疑いに対する人の判断は Task 6 で確かめる。

## Task 5: Fix once and re-evaluate, only if Spec 3d did not pass

**Spec and dependencies:** `docs/sdd/specs/2026-12-23-html-save-check-design.md` の「合格の条件」の3つめと「エラーと拒否」。Task 4 が完了し、その記録がコミット済みであることが前提。Task 4 と同じ環境で行う。

**Deliverable:** Task 4 で Spec 3d の合格の条件を満たした場合は、全11課題に届かなくても何も変えず、そのことを報告して完了とする。

満たさなかった場合は、実行する側が原因の要約を人に見せ、次の答えを `[CONTEXT]` で渡す。答えがなければ何もせず `NEEDS_CONTEXT` を返す。

- 原因が設計書の範囲にあるか、あるならどう直すか。
- 再評価の実行ごとの上限額。

原因が範囲にないと人が答えた場合は、直さず、再評価もせずに報告して完了とする（Task 6 で未達として記録する）。範囲にある場合は、次を行う。

1. 設計書の「影響を受けるファイル」のうち、`docs/` を除く範囲だけを直し、失敗を再現するテストを足してコミットする。検査の規則、採点、ターン上限、課題は変えない。
2. Task 4 の結果のディレクトリに `-superseded-1` を付けて名前を変える。削除しない。
3. 手順1のコミットを revision として、Task 4 の手順1から手順8を行う。課題の確かめ方の記録は `case-names-check-3d-2.txt` に残す。
4. 評価文書に「直しと再評価」の小節を足し、直した原因、変えた内容、Task 4 の手順9と同じ項目を書いて、このファイルだけをコミットする。
5. 再評価でも届かなければ、それ以上直さずに報告して完了とする。この Task を2回以上行わない。

### Verification

- `AC-11`: 直した場合は、`uv run --with pytest pytest` と `bun test adapters/opencode` がすべて通り、すべての `skills/*/SKILL.md` が 16,000 文字以下であることを確かめる。件数を残す。
- `AC-13`: 再評価をした場合は、Task 4 の `AC-13` と同じ確かめ方を再評価の依頼に対して行う。
- `AC-14`: 再評価をした場合は、Task 4 の `AC-14` と同じ確かめ方を新しい2つの結果に対して行う。
- `AC-15`: 再評価をした場合は、Task 4 の `AC-15` と同じ確かめ方を新しい結果に対して行う。
- `AC-16`: `.sdd/evals/` に `interview-alignment-3d-after-superseded-2` がなく、直しのコミットが1回以内であることを確かめる。直した場合は、評価文書の原因と変更が `git diff` と一致し、不合格と未測定の全回に原因があることを確かめる。直さなかった場合は、`git diff --name-only BASE..HEAD` が空であることを確かめる。出力を残す。

## Task 6: Record the human checks, completion, and roadmap

**Spec and dependencies:** `docs/sdd/specs/2026-12-23-html-save-check-design.md` の「合格の条件」「ロードマップの更新」。Task 5 の完了が前提。Spec 3 の `AC-10` は `docs/sdd/specs/2026-12-03-interview-alignment-design.md`、Spec 3a の `AC-10` は `docs/sdd/specs/2026-12-04-interview-followup-design.md`、Spec 3b の `AC-17` は `docs/sdd/specs/2026-12-08-interview-open-items-case-names-design.md`、Spec 3c の `AC-11` は `docs/sdd/specs/2026-12-11-interview-closeout-design.md` にある。

**Deliverable:** 実行する側が最後の評価の記録を人に見せ、悪化の疑いがある課題ごとに、受け入れるかと、受け入れる場合の理由を `[CONTEXT]` で渡す。疑いがなければ、その確認を渡す。答えがなければ何も書かず `NEEDS_CONTEXT` を返す。人の答えを推測して書かない。

評価文書の「Spec 3d の評価」に「人の判断」と「完了の記録」の小節を足す。

- 3課題の条件を満たした場合: Spec 3d を完了として記録する。満たさなかった場合: 未達として記録する。どちらも最後の評価のラベル、revision、合格回数を書く。
- 全11課題が 2/3 以上の場合: Spec 3、3a、3b、3c も完了として記録する。各設計書の合格の条件を、Spec 3d の「全11課題がそれぞれ 2/3 以上」で満たしたとみなすことを書く。届かない場合: この4つは未達のままと書く。
- 人が悪化を受け入れない課題がある場合は、完了と書かず、`NEEDS_CONTEXT` を返す。

ロードマップの Markdown は、Spec 3d の状態、条件を満たした場合の Spec 3、3a、3b、3c の状態、「先行修正と Spec の分割」の冒頭の文、次の作業（Spec 4 の設計）だけを変える。HTML は本文を先に直し、指紋の更新を最後にする。評価文書とロードマップの Markdown と HTML だけをコミットする。

### Verification

- `AC-12`: この plan の基点から `HEAD` までで、`git diff --name-only <基点>..HEAD -- adapters/opencode adapters/cursor adapters/herness scripts/sddlib/html_policy.py scripts/sdd-html-pre-commit evals docs/sdd/plans` が空で、`docs/sdd/specs` の差分がロードマップの Markdown と HTML だけであることを確かめる。出力を残す。
- `AC-16`: 評価文書に、悪化の疑いがある課題ごとの人の判断と、受け入れる場合の承認と理由（または疑いがないことの確認）があり、`[CONTEXT]` の答えと一致することを確かめる。人の答えにない判断があれば不合格とする。
- `AC-17`: 使い捨てのスクリプトで、最後の評価の `result.json`（差し替えを含む）から課題ごとの合格回数を計算し、評価文書とロードマップの Spec 3、3a、3b、3c、3d の状態が条件どおりであることを確かめる。11課題に届かないのに Spec 3 から 3c を完了とした場合は不合格とする。次の作業が Spec 4 の設計で、`html-docs check --paths` が `allow` を返すことも確かめる。出力を残す。
- `AC-11`: `uv run --with pytest pytest` と `bun test adapters/opencode` がすべて通ることを確かめ、件数を残す。
