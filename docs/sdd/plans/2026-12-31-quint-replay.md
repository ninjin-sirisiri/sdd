# Quint Replay Implementation Plan

**Goal:** 設計書の Quint から作った手順を本物のコードで再生し、実装と仕様のずれを、完了の前と後からの変更で見つけられるようにする。

**Architecture:** 今ある `quint-spec` に、設計書の Quint の写しを作る `export` と、固定した版の Quint で再生のコマンドを動かす `replay` を足す。3言語の見本を本物のライブラリで再生し、ずれを見つけられることを確かめる。計画、実装、仕上げの手順は `skills/sdd/references/quint-replay.md` に集め、各 skill からはそこへ送る。

**Tech Stack:** Python 3.11+ の標準ライブラリ、Quint `0.35.1`、Node.js、Rust、`quint-connect` 0.1.2、`@firfi/quint-connect` 4.1.0、`pytest-quint-connect` 1.12.0、Markdown の skill、pytest。

**Spec:** `docs/sdd/specs/2026-12-31-quint-replay-design.md`

## Global Constraints

- `**Quint:** required` の設計書を、Rust、JS/TS、Python で実装するときは、再生を必須にする。
- ほかの言語では、決まりごとに普通のテストを書き、再生していないことを計画と再生の記録に書く。
- 再生のテストはプロジェクトに残し、普段のテストとは別に動かす。
- 再生を動かせない場合やぶつかった場合は、止めて人に聞く。
- 再生できない決まりは、計画に、理由と代わりの確かめ方を書いて承認をもらう。
- 決まりごとに、コードをわざと1か所壊し、再生が状態の違いで不合格になることを確かめる。わざと壊したコードは、コミットしない。
- 再生は、最大20手の手順を100通り、毎回同じ手順で試す。計画ごとに変えられる。
- ライブラリの版を、試したものに固定する（Rust 0.1.2、JS/TS 4.1.0、Python 1.12.0）。
- `replay` は何も取得せず、プロジェクトのファイルを変えない。Quint が一度も呼ばれなければ `error` とする。
- 前の決まりを変える設計書には、変えない決まりも含めて、すべての決まりを文章と Quint で書く。
- 承認済みの設計書と計画、HTML の規則は変更しない。
- リポジトリの自動テストは、ネットワークと AI を使わない。`scripts/` は Python の標準ライブラリだけで動く。
- すべての `skills/*/SKILL.md` は 16,000 文字以下にする。
- AI を呼ぶ評価は行わない。

## File Structure

- `scripts/sddlib/quint_spec.py`: `export` と `replay` を足す（Task 1）
- `tests/test_quint_replay.py`: 上のテスト（新規、Task 1）
- `.claude-plugin/plugin.json`: バージョン（Task 1）
- `docs/evaluations/fixtures/quint-replay/`: 3言語の見本と、確かめるスクリプト（新規、Task 2）
- `docs/evaluations/quint-replay.md`: 本物のライブラリで確かめた結果（新規、Task 2）
- `tests/test_quint_replay_fixtures.py`: 見本の版と写しのテスト（新規、Task 2）
- `skills/sdd/references/quint-replay.md`: 再生の手順（新規、Task 3）
- `skills/sdd-design/references/quint.md`、`exploration.md`、`spec-sections.md`: 前の決まりを変えるときの手順（Task 3）
- `skills/sdd-plan/SKILL.md`、`skills/sdd-execute/SKILL.md`、`skills/sdd-execute/implementer-prompt.md`、`skills/sdd-finish/SKILL.md`、`skills/sdd/SKILL.md`: 手順へ送る文（Task 3）
- `tests/test_quint_replay_skill.py`: 手順の文面のテスト（新規、Task 3）
- `README.md`、`CONTEXT.md`、ロードマップ: 使い方、用語、状態（Task 3）

skill の文章、`README.md`、`CONTEXT.md` は英語、評価の文書は日本語で書く。

## Replay

この plan では、設計書の Quint を再生しない。

| 決まり | 再生 | 理由 | 代わりの確かめ方 |
|---|---|---|---|
| `neverDoneWithDrift`、`neverDoneUntested`、`neverCommitBroken`、`neverExcuseUnasked`、`neverHideClash` | しない | 設計書の Quint が表すのは、AI と人が仕事を進める順序である。その順序を状態として持つコードはなく、skill の文章が指示するだけなので、呼び出して比べるものがない | Task 3 のテストで、それぞれの指示が文面にあり、1つでも消すと不合格になることを確かめる |

この確かめ方で分かるのは、指示が書かれていることまでである。AI が指示を守るかは、設計書のとおり測らない。

## Task 1: Copy the Quint of a spec and run a replay with the pinned Quint

**Spec and dependencies:** 設計書の「`quint-spec` に足す操作」「Agent decisions」。[Spec 1 の設計書](../specs/2026-12-30-quint-spec-check-design.md)の「後の作業と共有する契約」にある `extract` と、固定した版の Quint を使う。前の Task への依存はない。

**Deliverable:** `scripts/sddlib/quint_spec.py`、`tests/test_quint_replay.py`、`.claude-plugin/plugin.json`。

今ある `extract()`、`find_tools()`、`_stop_group()`、`NODE_BROKEN` を使い、同じ処理を2つ作らない。`status`、`install`、`extract`、`check` の動作と結果は変えない。

**`export <spec>.md <copy>.qnt`**

- 1行目は `// Generated from <path> by quint-spec. Do not edit.` とし、2行目から `extract` の結果をそのまま置く。`<path>` は、写しのあるフォルダから設計書への相対パスにする。動かした場所で内容が変わるのを防ぐためである。
- 写しの場所にファイルがあり、1行目がこの形でなければ、何も書かずにエラー（終了コード2）にする。この形なら、別の設計書から作ったものでも置き換えてよい。前の決まりを変えるときに使うためである。
- 途中で失敗しても、書きかけの写しを残さない。
- `--check` は何も書かない。写しが同じなら終了コード0、違うか写しがなければ1、設計書を読めないなどの失敗は2にする。

**`replay -- <command> [args...]`**

- 一時ディレクトリに中継用の `quint` を置き、`PATH` の先頭に足す。Rust のライブラリは `PATH` の `quint` を呼ぶ。`QUINT`（Python のライブラリ）と `QUINT_BIN`（JS/TS のライブラリ）にも中継用の `quint` の絶対パスを、`QUINT_HOME` に固定した版の `home` を、`QUINT_BACKEND` に `typescript` を設定する。
- 中継用の `quint` は、受け取った引数を記録してから、固定した版を呼ぶ。`run` と `test` で `--backend` も `--backend=...` もなければ、`--backend typescript` を足す。既定の `rust` は、別の部品を取得しようとする。ほかの引数、標準入出力、終了コードはそのまま渡す。
- Quint が呼ばれたと数えるのは、`run` と `test` だけにする。版の確認だけで、手順を作っていない場合に合格と見えるのを防ぐためである。
- コマンドの出力は標準エラーへそのまま流し、標準出力には結果の JSON だけを出す。JSON は `result`、`version`、`command`、`exit_code`、`quint_calls`、`reason` を持つ。
- 時間の上限は設けない。中断されたら、コマンドが始めたプロセスもすべて止める。

| `result` | 条件 | 終了コード |
|---|---|---|
| `passed` | コマンドが0で終わり、`run` か `test` が1回以上呼ばれた | 0 |
| `failed` | コマンドが0以外で終わった。`reason` で、状態の違いとほかの失敗を出力で見分けるよう伝える | 1 |
| `error` | コマンドを始められない、0で終わったが `run` も `test` も呼ばれなかった、Node.js はあるが動かない | 2 |
| `not-run` | Node.js か固定した版の Quint がない。コマンドは始めない | 3 |

`.claude-plugin/plugin.json` の `version` を `0.11.0` にする。

### Verification

- `AC-02`: `tests/test_quint_replay.py` で、`export` した写しの1行目と2行目以降、設計書の SHA-256 が前後で同じこと、違うフォルダから動かしても同じ内容になること、手で書いたファイルを上書きせず中身が残ること、別の設計書から作った写しは置き換えることを調べる。`--check` は、同じ、1文字違う、写しがない、設計書が壊れている、の4つで終了コードを調べ、どの場合もファイルの一覧と中身が変わらないことを確かめる。どれか1つでも違えば不合格。pytest の出力を残す。
- `AC-03`: 偽の `node`、`quint`、再生のコマンドを使い、道具の状態（そろっている、Node.js がない、Node.js が動かない、Quint がない）、コマンドの終わり方（成功、失敗、始められない）、Quint の呼ばれ方（なし、`--version` だけ、`run`、`test`）の組み合わせをすべて試し、`result` と終了コードが上の表のとおりであることを調べる。道具がないときにコマンドが一度も動かないこと、偽の `npm` が一度も呼ばれないこと、プロジェクトの `git status --porcelain` が空であること、`--backend` の足し方、4つの環境変数、中断の後にプロセスが残らないことも調べる。`--version` だけの呼び出しを `passed` にする実装は、不合格になる。
- `AC-15`: `python3 -m pytest -q tests/test_quint_replay.py tests/test_quint_spec.py` が、ネットワークと本物の Quint を使わずに通る。今ある `test_only_the_standard_library_is_imported` も通ることを確かめる。

最後に `python3 scripts/plugin-version --base origin/main` を実行し、出力を報告に残す。

## Task 2: Prove that the pinned libraries find a drift

**Spec and dependencies:** 設計書の「背景」「対象」「つなぎのコードの決まり」「確かめ方」。Task 1 の `export` と `replay` を使う。

**Deliverable:** `docs/evaluations/fixtures/quint-replay/`、`docs/evaluations/quint-replay.md`、`tests/test_quint_replay_fixtures.py`。

見本は、定員2人の予約機能とする。設計書の形の `spec.md` に、「定員を超えない」「先に待った人から呼ぶ」「同じ人は二重に予約できない」の3つの決まりを、文章と Quint で書く。二重の予約は、起きないように手順から除くのではなく、断られる操作として Quint に書く。除くと、コードが断らなくても再生で気づけない。`quint-spec check` に合格させ、写しは `quint-spec export` で作る。

`rust/`、`js/`、`python/` に、それぞれ次を置く。

- 予約機能のコード。環境変数 `REPLAY_DRIFT` が `capacity`、`order`、`twice` のときだけ、対応する決まりを破る。何もなければ仕様どおりに動く。
- つなぎのコード。設計書の「つなぎのコードの決まり」に従う。
- 固定した版の依存。Rust は `=0.1.2`、JS/TS は `4.1.0`、Python は `==1.12.0` と書く。

試作で分かったことを使う。

- Rust は、`anyhow` と `serde` を直接の依存に足す。`QUINT_VERBOSE=2` はコンパイルのときに読まれ、これがないと状態の違いが出ない。
- JS/TS は、`backend: "typescript"` を指定し、`stateCheck` で状態を比べる。`stateCheck` を省くと、動くかどうかしか調べない。
- Python は、`convention` を `mbt`、`quint_version` を `0.35.1` にし、`actions` に `init` も書く。`--quint-fresh` を付け、前の手順を使い回させない。`--quint` は `=` でつないで渡すか、環境変数 `QUINT` に任せる。
- Python のファイル名は、リポジトリの普段の pytest に拾われない名前にし、コマンドで直接指定する。

`verify.py` は、見本を一時ディレクトリに写してライブラリを取得し、3言語のそれぞれを、仕様どおり、3つのずれ、元に戻した状態の順に `quint-spec replay` で動かす。3言語は同時に動かす。ずれた場合は、`failed` であることに加え、出力にずれた操作と、仕様とコードの状態の両方があることを確かめる。結果を1つの JSON で出し、期待と1つでも違えば0以外で終わる。リポジトリには何も残さない。

`docs/evaluations/quint-replay.md` に、日時、環境（OS、Node.js、Rust、Python の版）、実行したコマンド、15回の結果の表、言語ごとのずれの表示の抜粋、この結果から言えないことを書く。人の名前、メールアドレス、セッションの URL は書かない。

この Task は、npm、crates.io、PyPI からライブラリを一時ディレクトリに取得する。この plan の承認を、その承諾とする。リポジトリの依存には足さない。取得できない場合は、結果を作らずに止めて人に聞く。

### Verification

- `AC-01`: `python3 docs/evaluations/fixtures/quint-replay/verify.py` を本物の Quint で実行し、3言語とも、仕様どおりは `passed`、3つのずれはそれぞれ `failed` で操作と状態の違いが表示され、元に戻すと `passed` になることを確かめる。コンパイルの失敗や例外で `failed` になった回があれば不合格。JSON の全体を `.sdd/reports/` に、要約を `docs/evaluations/quint-replay.md` に残す。
- `AC-03`: 同じ実行で、どの回も `quint_calls` が1以上であることと、`QUINT_HOME` の中のファイルの一覧が前後で同じで、`rust` の部品が取得されていないことを確かめる。
- `AC-15`: `tests/test_quint_replay_fixtures.py` で、見本の写しが `spec.md` と同じこと、3つの依存の版が上の値に固定されていること、つなぎのコードがすべての操作の名前を持つことを、ネットワークを使わずに調べる。版を1つ変えた写しで不合格になることも確かめる。

最後に `git status --porcelain` を実行し、この Task の成果物以外が増えていないことを報告に残す。

## Task 3: Make planning, implementing, and finishing use the replay

**Spec and dependencies:** 設計書の「対象」「流れ」「順序の決まり」「つなぎのコードの決まり」「再生の記録」「前の決まりを変えるとき」。Task 1 のコマンドと結果の名前、Task 2 で動いた言語ごとのコマンドと設定を使う。

**Deliverable:** `skills/sdd/references/quint-replay.md`、`skills/sdd-design/references/{quint,exploration,spec-sections}.md`、`skills/sdd-plan/SKILL.md`、`skills/sdd-execute/SKILL.md`、`skills/sdd-execute/implementer-prompt.md`、`skills/sdd-finish/SKILL.md`、`skills/sdd/SKILL.md`、`tests/test_quint_replay_skill.py`、`README.md`、`CONTEXT.md`、`docs/sdd/specs/2026-12-30-quint-specs-roadmap.md` と、自動で作られる HTML。

`quint-replay.md` は次の節を、この見出しで置く。

- `## When it applies`: `**Quint:** required` の設計書と3言語の組み合わせで必須とする。ほかの言語では、決まりごとに普通のテストを書き、再生していないことを計画と記録に残す。`**Quint:** none` では新しく作らない。
- `## Plan it`: 言語、Node.js、Quint、ライブラリの条件を調べ、動かせなければ計画を保存する前に止めて聞く。計画の `## Replay` に、決まりごとの再生の有無、しない理由と代わりの確かめ方、ライブラリの名前と版、写しとテストの場所、コマンドを書く。計画の承認が、開発用の依存を足す承諾になる。再生の作業は、その機能を作る Task の中に書く。
- `## Write the driver`: 本物のコードを呼び、本物の状態を読む。期待値を実際の値として返さない。手順ごとに新しい状態から始める。知らない操作は失敗にする。比べない状態は、理由を記録に書く。3言語の設定を、Task 2 の見本を指して短く示す。再生は普段のテストと別のコマンドにする。
- `## Run it`: `export` と `replay` の使い方と、4つの `result` ごとの次の動作を表にする。
- `## When the replay fails`: 状態の違いなら、コードを仕様に合わせて直す。仕様のほうが間違っていそうなら、止めて聞く。写し、つなぎのコード、Quint を書き換えて合格にしない。
- `## Break each rule once`: 再生に合格し、正しいコードをコミットしてから、決まりごとに1か所壊す。状態の違いで不合格になることを確かめ、コンパイルの失敗や例外は数えない。気づけなければ、つなぎのコードを直してやり直す。壊したコードはコミットしない。元に戻し、差分がないことを確かめ、もう一度再生して合格するまで完了にしない。
- `## When it cannot run`: 止めて理由を伝え、環境を直すか、今回だけ普通のテストで代えるかを聞いて待つ。AI だけの判断で代えない。例外は今回だけとし、理由と一緒に記録する。承認の後に再生できない決まりが見つかった場合も、止めて聞く。
- `## Keep the record`: `docs/sdd/replays/<name>.md` に、設計書の「再生の記録」の項目を書く。HTML は作らない。短い見本を載せる。
- `## Later changes`: 仕上げの前と、計画のない小さな変更を完了と伝える前に、記録されたすべての再生を最後のコードで動かす。前の合格や例外を使わない。記録がなければ何もしない。変えるつもりのない再生が新しい決まりとぶつかったら、人が決めるまで再生と Quint を書き換えず、完了にもしない。
- `## Replace an earlier replay`: 前の決まりを変える設計書の実装では、写しと再生を置き換え、記録の「今有効な設計書」を更新し、決まりごとに壊して試す。

各ファイルには、次だけを足す。

- `quint.md`: `## Change rules of an earlier spec` の節。変えない決まりも含めて全部を文章と Quint で書くこと、「変える」「そのまま」「なくす」の一覧を保存の前に人へ見せて確かめてもらうこと、`## Changed rules` に残すこと、前の設計書と計画を変えないこと、複数の設計書にまたがる場合と、再生がまだない場合の扱いを書く。
- `exploration.md`: `docs/sdd/replays/` の記録を設計の調査で読み、変えようとしている決まりを調べる文。
- `spec-sections.md`: `## Changed rules` が要る場合の1文。
- `sdd-plan`: `## Replay` の節を書く条件と、手順へ送る文。
- `sdd-execute` と `implementer-prompt.md`: `## Replay` のある計画では手順を読んで従い、終わるまで Task を完了にしない文。`implementer-prompt.md` では、止めて聞く場面で `NEEDS_CONTEXT` を返す。
- `sdd-finish`: メニューの前に `## Later changes` に従う文。
- `sdd/SKILL.md`: 計画のない小さな変更でも、完了と伝える前に `## Later changes` に従う文。

`skills/sdd-execute/SKILL.md` は15,993字なので、意味を変えずに重複した言い回しを短くして収める。規則を削って収めない。短くした箇所は、前後の文を報告に並べる。`skills/sdd-design/SKILL.md` は変えない。

`README.md` の「Quint in specs」の後に「Replaying Quint on real code」の節を足し、使う条件、3言語と版、残るファイル、止まる条件、分からないことを書く。`CONTEXT.md` には、`docs/formats/context.md` の規則で「Replay」と「Replay record」を足す。ロードマップの Spec 2 の状態を、実装まで終わったことと結果の場所に直す。Markdown の保存の後、HTML は自動で作らせ、`html-docs check` で確かめる。

### Verification

どの条件も `tests/test_quint_replay_skill.py` で調べる。今ある `tests/test_quint_skill.py` と同じ形で、節ごとに必要な文を並べ、1つずつ消した写しで不合格になることを確かめる。pytest の出力を残す。

- `AC-04`: `## Later changes` に、最後のコードでの合格か人の例外が要ること、前の合格と例外を使わないことがあり、`sdd-execute` と `implementer-prompt.md` に、終わるまで Task を完了にしない文があるかを調べる。
- `AC-05`: `## Break each rule once` に、決まりごとに壊すこと、状態の違いだけを数えること、コンパイルの失敗と例外を数えないこと、気づけなければやり直すことがあるかを調べる。
- `AC-06`: 同じ節に、壊したコードをコミットしないこと、元に戻して差分がないことを確かめること、再生に合格するまで完了にしないことがあるかを調べる。
- `AC-07`: `## When it cannot run` に、止めて理由を伝えること、2つの選択肢、答えを待つこと、AI だけの判断で代えないことがあり、`## Run it` の `not-run` の行が、この節へ送ることを調べる。
- `AC-08`: `## Later changes` に、ぶつかったら聞いて待つこと、人が決めるまで再生と Quint を書き換えず、完了にもしないことがあり、`## When the replay fails` に、書き換えて合格にしないことがあるかを調べる。
- `AC-09`: `## Plan it` に `## Replay` の項目がすべてあり、`## When it cannot run` に、承認の後に見つかった決まりで止まることがあり、`sdd-plan` がこの手順へ送ることを調べる。
- `AC-10`: `## When it applies` に、ほかの言語での普通のテストと、計画と記録の両方に残すことがあるかを調べる。
- `AC-11`: `## Write the driver` の4つの決まりがあるかを調べる。
- `AC-12`: `## Write the driver` に普段のテストと別のコマンドにすることがあり、`## Keep the record` に、今有効な設計書、コマンド、版、決まりごとの結果、例外があるかを調べる。載せた見本が、その項目をすべて持つことも調べる。
- `AC-13`: `## Later changes` に、すべての再生を最後のコードで動かすことと、記録がなければ何もしないことがあり、`sdd-finish` と `sdd/SKILL.md` がこの節へ送ることを調べる。
- `AC-14`: `quint.md` の新しい節に、全部の決まりを書くこと、3つに分けた一覧を保存の前に見せること、`## Changed rules` に残すこと、前の文書を変えないことがあり、`## Replace an earlier replay` に置き換えがあるかを調べる。`exploration.md` が記録を読ませることも調べる。
- `AC-15`: 全件の pytest を4つに分けて同時に動かし、4つすべてが通ることを確かめる。`python3` で数えた `skills/*/SKILL.md` の文字数がどれも16,000以下であることと、`git diff` で消えた規則がないことを、1文ずつ確かめて報告に残す。言語ごとの版が、手順、`README.md`、Task 2 の見本で同じこともテストする。
- `AC-16`: `git diff --name-only origin/main -- docs/sdd/specs docs/sdd/plans` の結果が、この設計書、この plan、ロードマップとその HTML だけであることを確かめる。承認された後の設計書と plan に差分がないこと、`scripts/sddlib/html_policy.py`、`html_authored.py`、`html_worker.py`、`html_semantic.py` に差分がないことも確かめる。1つでも違えば不合格。
