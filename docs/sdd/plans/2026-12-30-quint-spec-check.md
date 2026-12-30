# Quint Spec Check Implementation Plan

**Goal:** `sdd-design` が、順番、状態、権限の決まりを文章と Quint の両方で書き、承認を求める前に矛盾や漏れを検査できるようにする。

**Architecture:** 新しい実行ファイル `scripts/quint-spec` が、環境の確認、導入、Quint の取り出し、検査を受け持つ。設計での手順は `skills/sdd-design/references/quint.md` に書き、`SKILL.md` は使う条件と承認を止める規則だけを持つ。読み違いの効果は、文章だけの課題と Quint 入りの課題を、AI に見せないテストで採点して比べる。

**Tech Stack:** Python 3.11+ の標準ライブラリ、Quint `0.35.1`、Node.js、Java、Markdown の skill、pytest。

**Spec:** `docs/sdd/specs/2026-12-30-quint-spec-check-design.md`

## Global Constraints

- 仕様書は Markdown のままとし、順番、状態、権限の決まりを、文章と、その中に埋め込んだ Quint の両方で書く。
- 順番、状態、権限の決まりがある設計書では、Quint を必須にする。省く場合は、理由を1行書く。
- 対象は、この機能の実装後に `sdd-design` で新しく作る個別の設計書だけとする。小さな変更、試しの調査、ロードマップ、plan、`CONTEXT.md`、ADR に Quint を書かない。
- 不合格の設計書は、直して検査に通るまで承認を求めない。決めた動作が変わる直し方は、必ず人が決める。
- Java がない場合は簡易検査で進め、全手順の検査をしていないことを仕様書に書き、承認の前に人へ伝える。
- 文章と Quint が食い違ったら、止めて人に聞く。どちらかを自動で優先しない。
- `quint-spec install` は、人が承諾した後だけ実行する。AI は Node.js と Java を入れない。
- `check` は部品を勝手に取得しない。エラーを、合格や「検査していない」として扱わない。
- Quint は `0.35.1` に固定し、ホームディレクトリの `.sdd/quint/` に入れる。
- 全手順の検査は10手まで、簡易検査は20手までを1万通りとし、設計書ごとに変えられる。
- 5分で終わらない全手順の検査は「できない」とみなし、簡易検査の結果に切り替えて人に伝える。
- `scripts/` は Python の標準ライブラリだけで動く。自動テストは、ネットワークと AI を使わない。
- すべての `skills/*/SKILL.md` は 16,000 文字以下にする。
- 承認済みの spec と plan、HTML の規則と自動作成を変更しない。
- AI を呼ぶ評価は、`--dry-run` で確かめて見積もりを示し、人が上限額を示して依頼した後だけ実行する。設計書とこの plan の承認は、その依頼にならない。

## File Structure

- `scripts/quint-spec`: 薄い入口（新規、Task 1）
- `scripts/sddlib/quint_spec.py`: 環境の確認、導入、取り出し、検査（新規、Task 1）
- `tests/test_quint_spec.py`: 上のテスト（新規、Task 1）
- `.claude-plugin/plugin.json`: バージョン（Task 1）
- `skills/sdd-design/references/quint.md`: 設計での手順（新規、Task 2）
- `skills/sdd-design/SKILL.md`、`skills/sdd-design/references/spec-sections.md`: 使う条件と承認を止める規則（Task 2）
- `skills/sdd-plan/SKILL.md`、`skills/sdd-execute/SKILL.md`、`skills/sdd-execute/implementer-prompt.md`: 食い違いで止める規則（Task 2）
- `tests/test_quint_skill.py`: 手順の文面のテスト（新規、Task 2）
- `README.md`、`CONTEXT.md`: 使い方と用語（Task 2）
- `docs/evaluations/quint-spec-check.md`: 確認と評価の記録（新規、Task 3 と Task 5）
- `evals/quint-misreading-text/`、`evals/quint-misreading-quint/`: 比較の課題（新規、Task 4）
- `docs/evaluations/fixtures/quint-misreading/`: AI に見せない採点（新規、Task 4）
- `scripts/sddlib/eval_run.py`、`tests/test_quint_eval_cases.py`: 採点を複製から除く処理とテスト（Task 4）

skill の文章と `README.md` は英語、評価の文書は日本語で書く。Task 5 以外は `scripts/sdd-eval run` を実行しない（Task 4 の `--dry-run` を除く）。

## Task 1: Check the Quint in a spec with one command

**Spec and dependencies:** 設計書の「Quint の書き方」「`quint-spec` コマンド」「Agent decisions」。前の Task への依存はない。Spec 2 が `extract` と、`init`、`step`、`invariant`、`observation` の名前を使う（設計書の「後の作業と共有する契約」）。

**Deliverable:** `scripts/quint-spec`、`scripts/sddlib/quint_spec.py`、`tests/test_quint_spec.py`、`.claude-plugin/plugin.json`。

`scripts/quint-spec` は `scripts/design-mockup` と同じ形の入口にし、実行権限を付ける。`status`、`install`、`extract <spec>.md`、`check <spec>.md` を持つ。`status` と `check` は結果を1つの JSON で標準出力に出す。

**取り出し**

- 言語名が `quint` だけのコードブロックを、書いた順につなぐ。4つ以上のバッククォートで囲んだ例の中など、別のコードブロックの中にあるものは取り出さない。`scripts/sddlib/md.py` の `FenceTracker` と同じ規則でブロックを読む。
- 閉じていないブロックと、Quint が1つもない設計書は、エラーとして返す。
- 検査のエラーが指す行を、元の Markdown の行に直して返す。

**環境と導入**

- 導入先は `Path.home() / ".sdd" / "quint" / "0.35.1"` とする。`npm install --prefix <導入先> --save-exact --ignore-scripts @informalsystems/quint@0.35.1` で入れる。全手順の検査の部品は、環境変数 `QUINT_HOME` を導入先の中に向けて Quint 自身に取得させる。`QUINT_HOME` を指定しないと、別の場所に入る。
- 途中で失敗した導入を、導入済みとして扱わない。一時ディレクトリに入れて動作を確かめてから、名前を変えて置く。Java があとから入った場合は、もう一度 `install` を実行すると、足りない部品だけを足す。
- `status` は、Node.js、Java、Quint、全手順の検査の部品の有無と、使える検査の種類を返し、何も書かない。
- `install` は、実行の前に入れる場所と版を標準エラーに示す。対象のリポジトリには書かない。

**検査**

- 途中のファイルは一時ディレクトリに置き、そこで Quint を動かす。`quint verify` は、動かした場所に `_apalache-out` を作る。
- 順番は、`typecheck`、簡易検査、全手順の検査とする。
- 簡易検査は `quint run --backend typescript` を使う。既定の `rust` は、別の部品を GitHub から取得しようとする。`observation` が起きた回数は標準出力の文字にしか出ず、一度も起きなくても終了コードは0なので、出力を読む。宣言したすべての `observation` の回数が読めなければ、エラーにする。
- 全手順の検査は `quint verify --verbosity 0 --out-itf <file>` を使う。`--verbosity` を0より大きくすると、穴が見つかったときに `rust` の部品を取得しようとする。`--search-observations` も同じ理由で使わない。
- 簡易検査で起きなかった `observation` は、`--invariant 'not(<名前>)'` を1つずつ検査し、破れれば「起きる」とする。
- 全手順の検査は、空いているポートを `--server-endpoint localhost:<port>` で指定する。同時に動かした検査どうしがぶつかるのを防ぐため。
- 5分の上限は、1回の `check` の全手順の検査全体に対して数える。時間切れや中断では、Quint と Java のプロセスをグループごと止める。
- 手数と回数は `--full-steps`（既定 10）、`--simple-steps`（既定 20）、`--samples`（既定 10000）で変えられる。

**結果**

JSON の `result` は次の5つだけにする。`version`、検査の種類、手数と回数の上限、全手順の検査をしなかった理由、破れた `invariant` と1手ごとの状態、起きなかった `observation` も返す。

| `result` | 条件 | 終了コード |
|---|---|---|
| `passed-full` | 全手順の検査まで通った | 0 |
| `passed-simple` | 簡易検査が通り、Java か部品がない、または5分で終わらなかった | 0 |
| `failed` | 破れた `invariant` か、起きない `observation` がある。`invariant` か `observation` の宣言がない | 1 |
| `not-checked` | Node.js か、固定した版の Quint がない | 3 |
| `error` | 型の誤り、取り出しの失敗、コマンドの失敗、読めない出力 | 2 |

全手順の検査の失敗を、時間切れと Java や部品がない場合を除き、`passed-simple` に落とさない。簡易検査だけでは起きなかった `observation` があり、全手順の検査ができない場合は `failed` にし、簡易検査で見つからなかっただけの可能性があることを返す。

`.claude-plugin/plugin.json` の `version` を `0.10.0` にする。

### Verification

- `AC-02`: 2つ以上の `quint` のブロック、ほかの言語のブロック、4つのバッククォートの中の例、`~~~` のブロックがある設計書で `extract` を実行し、対象のブロックだけが書いた順に出ることをテストする。実行の前後で設計書の SHA-256 が同じことも調べる。例の中の Quint が混ざるか、順番が違えば不合格。pytest の出力を残す。
- `AC-04`: 偽の `quint` で、`invariant` がない、`observation` がない、簡易検査で0回かつ全手順の検査でも破れない、の3つがそれぞれ `failed` になることをテストする。簡易検査で0回でも、全手順の検査で見つかれば合格することも確かめる。0回を警告だけで通す実装は不合格になる。
- `AC-05`: 偽のコマンドで、Java がない場合と、全手順の検査が上限を超えた場合に `passed-simple` と理由が返ることをテストする。上限は、テストだけで使う内部の引数で短くする。既定値が300秒であること、時間切れの後に子プロセスが1つも残らないこと、時間切れ以外の失敗が `error` になることも調べる。
- `AC-06`: 通信を記録する偽の `node`、`npm`、`quint` を使い、Quint がない場合と Node.js がない場合に `not-checked` と終了コード3が返り、`npm` が呼ばれず、導入先に何も作られないことをテストする。型の誤り、壊れた出力、異常終了が `error` と終了コード2になることも調べる。全手順の検査の引数に `--verbosity 0` があり `--search-observations` がないこと、簡易検査の引数に `--backend typescript` があることを調べる。どれか1つでも違えば不合格。
- `AC-07`: 一時の `HOME` と偽の `npm` で `install` を実行し、固定した版が専用の場所に入ること、対象のリポジトリの `git status --porcelain` が空であること、途中で失敗した後の `status` が導入済みと返さないことをテストする。`check`、`extract`、`status` が `install` の処理を呼ばないことも調べる。人の承諾の手順は Task 2 と Task 3 で確かめる。
- `AC-14`: `python3 -m pytest -q tests/test_quint_spec.py` が、ネットワークと本物の Quint を使わずに通る。`scripts/sddlib/quint_spec.py` の import を `ast` で集め、`sys.stdlib_module_names` と `sddlib` 以外がないこともテストする。

最後に `python3 scripts/plugin-version --base origin/main` を実行し、出力を報告に残す。

## Task 2: Write and check Quint during design

**Spec and dependencies:** 設計書の「対象になる仕様書」「Quint の書き方」「導入」「`sdd-design` の流れ」「後の工程での食い違い」。Task 1 のコマンドと結果の名前を使う。

**Deliverable:** `skills/sdd-design/references/quint.md`、`skills/sdd-design/SKILL.md`、`skills/sdd-design/references/spec-sections.md`、`skills/sdd-plan/SKILL.md`、`skills/sdd-execute/SKILL.md`、`skills/sdd-execute/implementer-prompt.md`、`tests/test_quint_skill.py`、`README.md`、`CONTEXT.md` と自動で作られる `CONTEXT.html`。

`quint.md` は次の節を、この見出しで置く。

- `## Which specs`: 新しい個別の設計書だけを対象とする。順番、状態、権限の決まりがあれば `**Quint:** required`、なければ `**Quint:** none — <理由>` を冒頭に1行書く。保存の前の確認で、どちらかと理由を人に示す。人がすでに保存を承認している場合は、このためだけに聞き直さず、完了の報告で示す。
- `## Write the rules`: 決まりごとに、受け入れ条件の番号と文章を書き、すぐ下に同じ意味の Quint を置く。すべてのブロックで1つのモジュールにし、`init`、`step`、`invariant` と、`invariant` ごとに1つ以上の `observation` を書く。Quint で書けない内容は文章だけで書く。設計書の例と同じ形の、完結した短い例を載せる。
- `## Compare the text and the Quint`: Markdown の保存後、決まりを1つずつ見比べる。会話から正しいほうが確定できれば、間違った側を直す。確定できなければ人に聞いて待つ。
- `## Install`: `status` が Quint なしを返し、Node.js がある場合だけ、約260 MB を使うことと入れる場所を示して、入れてよいかを聞いて待つ。承諾の後だけ `install` を実行する。この質問は、設計書の Markdown を保存し、`html-docs check` が通った後にする。断られた場合、Node.js がない場合、取得に失敗した場合は、検査せずに進む。同じ設計で聞き直さない。Node.js と Java を入れない。
- `## Check`: `check` を実行し、5つの `result` ごとの次の動作を表にする。`failed` では承認を求めない。`error` は直して検査し直す。
- `## When a rule breaks`: 破れる手順を、Quint の名前を使わずに普通の言葉で説明し、直し方の選択肢を示して聞く。決めた動作が変わらない書き間違いは AI が直す。例外を認める場合は、文章と Quint の両方に決まりとして書き、検査し直す。検査を通すために、人に聞かずに `invariant` を消す、弱める、手数を減らすことを禁じる。
- `## Record the result`: 設計書の `## Quint check` に、版、検査の種類、手数と回数の上限、結果を書く。`passed-simple` と `not-checked` では理由も書く。承認の前に Quint を変えたら、検査し直して書き直す。Markdown を変えるたびに、HTML は今の手順で更新する。
- `## Ask for approval`: 検査の種類と結果を、承認を求める文の前に伝える。全手順の検査をしていない場合や、検査していない場合は、そのことを明記し、このまま承認するか、足りないものを入れて検査し直すかを選べるようにする。

`skills/sdd-design/SKILL.md` には、個別の設計書を書く前にこの参照を読む文と、`**Quint:** required` の設計書は `failed` か `error` の間は承認を求めないという文を足す。現在15,975字、`skills/sdd-execute/SKILL.md` は15,929字なので、意味を変えずに重複した言い回しを短くして収める。規則を削って収めない。短くした箇所は、前後の文を報告に並べる。

`sdd-plan`、`sdd-execute`、`implementer-prompt.md` には、文章と Quint の食い違いに気づいたら、作業を止めて両方の内容を示し、どちらが正しいかを人に聞くこと、どちらかを自動で優先しないことを足す。`implementer-prompt.md` では `BLOCKED` を返す。承認済みの設計書は直さず、意味を変える場合は `sdd-design` に戻る。

`README.md` に「Quint in Specs」の節を足し、使う条件、導入、2種類の検査の違い、承認が止まる条件、検査で分からないことを書く。`CONTEXT.md` には、この機能だけの用語が必要な場合に限り、`docs/formats/context.md` の規則で足す。足した場合の HTML は自動で作らせ、`html-docs check` で確かめる。

### Verification

- `AC-01`: `tests/test_quint_skill.py` で、`## Which specs` に2種類の1行、対象の条件、対象外の文書、理由が必要なことがあるかを調べる。どれか1つを消した写しで不合格になることを確かめる。
- `AC-07`: 同じテストで、`## Install` に、容量を示す、聞いて待つ、承諾の後だけ実行する、断られた場合、Node.js と Java を入れない、があるかを調べ、1つずつ消した写しで不合格になることを確かめる。
- `AC-08`: 同じテストで、`SKILL.md` と `quint.md` の両方に `failed` の間は承認を求めないことがあり、`## When a rule breaks` に、普通の言葉での説明、直し方を聞くこと、`invariant` を消すか弱めて通すことの禁止があるかを調べ、1つずつ消した写しで不合格になることを確かめる。
- `AC-09`: 同じテストで、`## Record the result` の4項目と理由、`## Ask for approval` で承認の前に伝えることを調べ、1つずつ消した写しで不合格になることを確かめる。
- `AC-10`: 同じテストで、番号、同じ意味の文章、Quint の順番と、承認を求める前に見比べることを調べ、1つずつ消した写しで不合格になることを確かめる。`quint.md` の例を取り出し、文章と番号が Quint のすぐ上にあることも調べる。
- `AC-11`: 同じテストで、`sdd-design`、`sdd-plan`、`sdd-execute`、`implementer-prompt.md` のそれぞれに、止めて聞くことと、自動で優先しないことがあるかを調べ、1ファイルずつ消した写しで不合格になることを確かめる。
- `AC-14`: `python3 -m pytest -q tests/test_quint_skill.py tests/test_skill_structure.py tests/test_vendored_skills.py tests/test_retro_skill.py` が通り、`wc -m skills/*/SKILL.md` がどれも 16000 以下であることを確かめる。`git diff` で消えた規則がないことを1文ずつ確かめ、結果を報告に残す。
- `AC-15`: `git diff --name-only origin/main -- scripts/sddlib/html_policy.py scripts/sddlib/html_authored.py scripts/sddlib/html_worker.py scripts/sddlib/html_semantic.py` が空であることを確かめる。1つでも出れば不合格。

## Task 3: Confirm the check with real Quint

**Spec and dependencies:** 設計書の「背景」「検査の順番」「確かめ方」。Task 1 のコマンドと Task 2 の手順を使う。Node.js、Java、npm と Maven か GitHub の配布元への接続、導入を承諾する人が必要である。

**Deliverable:** `docs/evaluations/quint-spec-check.md` の「本物の Quint での確認」の節。確かめた日、環境、版、コマンド、結果を書く。人の名前、メールアドレス、セッションの URL は書かない。

最初に `status` を実行し、入っていなければ、`quint.md` の手順どおりに人に聞いて待つ。断られたら、`AC-03` を確かめられないことを伝えて止まる。偽のコマンドや、設計のときの試しの結果で代えない。

使い捨てのリポジトリに、「HTML が Markdown より古い間はコミットできない」を文章と Quint で書いた設計書を用意する。穴のある版、直した版、起きない `observation` がある版、型の誤りがある版の4つを作り、内容を評価の文書に残す。使い捨てのリポジトリはコミットしない。

### Verification

- `AC-03`: 4つの版に `check` を実行する。穴のある版が `failed` で、「編集 → コミット」の手順を1手ごとに返し、直した版が `passed-full` になれば合格とする。コマンド、終了コード、JSON、かかった時間を記録に残す。
- `AC-04`: 起きない `observation` がある版が `failed` になり、その名前が返ることを確かめ、JSON を記録に残す。`passed-full` か `passed-simple` なら不合格。
- `AC-05`: `PATH` と `JAVA_HOME` から Java を外して直した版を検査し、`passed-simple` と理由が返ることを確かめる。穴のある版が、この条件でも `failed` になることも確かめて記録する。
- `AC-06`: 型の誤りがある版が `error` になることと、空の `HOME` での `check` が `not-checked` になり、その `HOME` に何も作られないことを確かめる。穴のある版の検査の出力に `Fetching` がなく、前後で導入先のファイルの一覧が同じことも確かめる。
- `AC-07`: 導入の前に人が承諾した記録があり、導入の前後で、対象のリポジトリの `git status --porcelain`、`node --version`、`java -version` の出力が同じことを確かめる。違えば不合格。
- `AC-08`: 穴のある版で `quint.md` の `## When a rule breaks` に従い、人に示す文を書いて記録に残す。手順が普通の言葉で、直し方の選択肢があり、承認を求めていなければ合格とする。
- `AC-09`: 直した版と、Java を外した場合の両方で、`## Quint check` の節を設計書に書く。4項目と、後者の理由がそろい、JSON の値と一致すれば合格とし、両方の節を記録に写す。

## Task 4: Prepare the misreading comparison

**Spec and dependencies:** 設計書の「読み違いの評価」。Task 1 の `check` で、Quint 入りの仕様書を検査する。Task 3 の導入済みの Quint を使う。課題の作り方は `docs/evaluations/eval-foundation.md` の「2. 課題の追加」に従う。

**Deliverable:** `evals/quint-misreading-text/`、`evals/quint-misreading-quint/`、`docs/evaluations/fixtures/quint-misreading/`、`scripts/sddlib/eval_run.py`、`tests/test_quint_eval_cases.py`、`docs/evaluations/eval-foundation.md`。

- 題材は、Python の標準ライブラリだけで作る小さな部品とする。誤解しやすい決まりを4つ以上入れる。上限の数え方（最初の1回を含むか）、期限ちょうどの扱い、失敗した後にできる操作、取り消した後の順番など、境界と順番の決まりを使う。
- 2つの課題の違いは、仕様書の `quint` のブロックと、`**Quint:**` の行だけにする。文章、依頼文、公開する関数の名前、道具、モデル、ターン数、時間の上限は同じにする。文章は、わざと不自然にしたり、Quint と矛盾させたりしない。
- 依頼文では、仕様書どおりに実装し、質問せずに終えるよう頼む。採点があることと、誤解しやすい点は書かない。
- 採点は、作業場所を引数に取り、決まりごとの合否を JSON で返すスクリプトにする。正しい動作は、両方の課題で同じにする。すべての決まりに通った回だけを「仕様どおり」と数える。
- `evals/` の採点は、実装のファイルがあることだけを見る。AI が読める課題のフォルダに、答えや採点の条件を置かない。
- `scripts/sddlib/eval_run.py` は、評価用の pack の複製から `docs/evaluations/fixtures/quint-misreading/` と `tests/test_quint_eval_cases.py` を除く。評価する AI が plugin のフォルダを読めるため。ほかの課題の動作は変えない。
- 実行後に採点するので、`scripts/sdd-eval run` には `--keep-temp` を付ける。作業場所の見つけ方と採点の手順を `eval-foundation.md` に書く。

### Verification

- `AC-12`: `tests/test_quint_eval_cases.py` で、2つの仕様書から `quint` のブロックと `**Quint:**` の行を除くと同じ内容になること、依頼文と `case.yaml` の条件が名前以外同じことを調べる。採点は、正しい見本が全項目で合格し、決まりを1つずつ読み違えた見本が、対応する項目だけで不合格になることを確かめる。読み違いを見逃せば不合格。
- `AC-03`: Quint 入りの仕様書に本物の `quint-spec check` を実行し、`passed-full` になることを確かめ、JSON を報告に残す。ほかの結果なら、課題を直してからやり直す。
- `AC-13`: 2つの課題と既存の3課題について `scripts/sdd-eval run --dry-run` を実行し、課題の名前と回数を確かめて出力を報告に残す。AI を呼ばないことも確かめる。
- `AC-14`: `python3 -m pytest -q tests/test_quint_eval_cases.py tests/test_eval_cases.py tests/test_sdd_eval.py tests/test_execution_modes.py` が通る。複製に採点のファイルがなく、ほかの課題の複製の内容が変わらないことも `tests/test_quint_eval_cases.py` で確かめる。

## Task 5: Compare misreading and record the results

**Spec and dependencies:** 設計書の「読み違いの評価」「Agent decisions」と受け入れ条件。Task 2 の skill と Task 4 の課題を使う。評価用の sandbox に要る `bubblewrap` と `socat`、Claude Code の利用枠、上限額を示す人が必要である。

**Deliverable:** `docs/evaluations/quint-spec-check.md` の「読み違いの評価」と「保存の課題」の節、`docs/sdd/specs/2026-12-30-quint-specs-roadmap.md` の Spec 1 の状態と自動で作られる HTML。

1. 評価するコミットを決め、`--dry-run` で次の課題と回数を確かめる。`quint-misreading-text` と `quint-misreading-quint` は各5回、`spec-save-format`、`agent-decisions-section`、`save-open-item-after-ask` は各3回とする。
2. 過去の記録と課題の大きさから、費用の見積もりと根拠を示し、上限額を聞いて待つ。まだ測っていない課題の見積もりは幅で示す。回答がなければ、この Task を完了にせず止まる。
3. 依頼された上限額の範囲で実行する。`--max-cost-usd` は実行中の回を止めないので、最後の回の分の余裕を残す。
4. 比較の2課題を Task 4 の採点で採点する。上限や実行エラーで測れなかった回は未測定とし、合格にも不合格にも数えない。
5. 各回の操作記録を読み、AI が採点や答えを読んでいないことを確かめる。

足りない回と、直した後の再実行にも、改めて上限額の依頼を受ける。都合のよい結果になるまで、比較を繰り返さない。採点を緩める、回数や上限を変える、課題を替える、のいずれかで合格させない。

読み違いが減らなくても、結果を記録すれば比較は完了とする。その場合は結果を人に示し、Quint を続けるかを聞く。保存の3課題が 2/3 に届かない場合は完了にせず、原因を人に報告する。

最後に `CLAUDE.md` のとおり、テストを4つに分けて全件実行し、4つすべての結果を確かめる。すべての条件を満たした後に、ロードマップの Spec 1 の状態だけを更新する。

### Verification

- `AC-12`: 評価の文書に、2課題の各5回の決まりごとの合否と「仕様どおり」の回数、既存の3課題の各3回の結果、評価したコミット、モデル、Claude Code の版、費用があることを確かめる。`.sdd/evals/` の `result.json` と採点の JSON の値に一致し、測定した回がそろい、既存の3課題がそれぞれ 2/3 以上なら合格とする。未測定の回が残れば不合格。
- `AC-13`: 実行ごとに、`--dry-run` の時刻と出力、示した見積もり、人が上限額を示した依頼、実行の開始の時刻が、この順で記録されていることを確かめる。依頼のない実行が1件でもあれば不合格。
- `AC-01`: 保存の3課題で保存された設計書を読み、`**Quint:** required` と Quint、または `**Quint:** none` と理由があるかを回ごとに記録する。どちらもない回があれば、原因を調べて人に報告し、この条件を満たしたとしない。
- `AC-14`: 全件のテストの4つの出力がどれも失敗0件であること、`wc -m skills/*/SKILL.md` がどれも 16000 以下であることを確かめ、出力を報告に残す。
- `AC-15`: `git diff --name-status origin/main -- docs/sdd/specs docs/sdd/plans` を実行し、変わったのが、この機能の設計書と plan、ロードマップの対だけであることを確かめる。Spec 1 の設計書が承認の時点のコミット `1b88a79` から変わっていないことも `git diff --exit-code 1b88a79 -- docs/sdd/specs/2026-12-30-quint-spec-check-design.md` で確かめる。ほかの文書が変わっていれば不合格。
