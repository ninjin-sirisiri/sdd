# HTML Auto Authoring (Spec 4, Revised) Implementation Plan

**Goal:** 自動作成を有効にしたリポジトリの Claude Code で、Markdown を編集すると、検査と確認に通った読みやすい HTML が自動で保存されるようにする。

**Architecture:** `PostToolUse` の `asyncRewake` の hook が HTML worker を起動し、道具を持たない `claude -p` に本文を書かせ、スクリプトが組み立て、検査、確認、保存を行う。新しい形の HTML は `authored-v1` として `html_policy.py` の共通の検査に加え、コミット前と CI でも同じ関数を使う。起動の重複と待ち合わせは、checkout ごとの `.sdd/html-worker/` に置くファイルロックで調整する。

**Tech Stack:** Python 3.11+ の標準ライブラリ、pytest（`uv run --with pytest pytest`）、Bun（`bun test adapters/opencode`）、Playwright（表示の確認）、Claude Code の hook と `claude -p`、`scripts/sdd-eval`。

**Spec:** `docs/sdd/specs/2026-12-24-html-auto-authoring-wait-design.md`

## Global Constraints

- 既定は無効。AI は、人が頼んだときだけ設定を変える。
- 無効なリポジトリ、OpenCode、Cursor の動作は変えない。
- 書く AI と確認する AI には、道具、hook、skill、MCP、`CLAUDE.md` を読み込ませず、ファイルを読み書きさせない。
- 書く AI の既定は `sonnet`、確認する AI の既定は `haiku`。認証は親の Claude Code と同じものを使い、別の API キーを求めない。
- 編集後に待つ時間は20秒。やり直しは2回まで（作成は合計3回まで）。
- 1文書の作成の上限は10分と 2 USD（見積もり、やり直しと確認を含む）。コミットと `html-docs check` の待ち時間の上限も10分。
- 確認を分ける単位は35項目。1つの図の箱は12個まで。
- 失敗時は古い HTML を残す。メインの AI やほかの方式に HTML を代わりに書かせない。
- 今の形と `semantic-v1` の検査は変えない。既存の HTML は一括で作り直さない。
- 承認済みの spec と plan は書き換えない。
- hook は人のインデックスを変えない。通す場合に「許可」とは答えない。
- 自動テスト、`html-docs check --staged`、`html-docs check --base` はモデルを呼ばない。
- `skills/*/SKILL.md` は 16,000 文字以下。
- モデルを呼ぶ評価は、人が上限額を示して頼んだときだけ行う。設計書の承認も plan の承認も、その依頼にならない。依頼がなければ `NEEDS_CONTEXT` を返し、別の方法で代えない。
- 採点を緩める、上限を上げる、課題や文書を替える、のいずれかで合格させない。直しと再確認は1回まで。
- 評価の依頼文、採点、ターン上限、時間の上限は変えない。
- 入力を1回だけ渡す `claude -p` では、メインの AI は、その編集の HTML worker が終わるまで待つ。対話の画面とストリーミング入力では待たない。
- 評価では、HTML の完成まで待つ時間も1回300秒の制限に含まれる。制限を超えた回は不合格に数える。
- 評価では、HTML worker が使う `claude` も、評価と同じ版にそろえる。

## File Structure

- `scripts/sddlib/html_auto_state.py`: リポジトリの設定の読み書き。最初の計画で作成済み。
- `scripts/sddlib/html_authored.py`（新規）: 項目分け、組み立て、`authored-v1` の検査。
- `scripts/sddlib/html_flow.py`（新規）: 流れ図の SVG の作成。
- `scripts/sddlib/html_worker.py`（新規）: AI の呼び出し、確認、やり直し、ロック、保存、記録。
- `adapters/claude/html_worker_hook.py`（新規）: Markdown の編集後の起動と、コミット前の待ち合わせ。
- `scripts/sddlib/html_policy.py`、`scripts/sddlib/html_docs.py`、`scripts/sddlib/eval_run.py`、`adapters/claude/html_docs_hook.py`: 既存の入口への追加。
- `hooks/hooks.json`、`adapters/claude/hooks.json.example`、`assets/sdd.css`、`docs/sdd/assets/sdd.css`、`skills/`、`README.md`、`tests/`。
- `docs/evaluations/html-auto-authoring.md`（新規）: 評価と人の確認の記録。

## Task 1: Finish the evaluation route and record the probes

**Spec and dependencies:** 設計書の「有効化」「背景」「モデルを呼ぶ評価」。コミット `d899598` に、最初の計画で作った次の2つがある。作り直さず、この Task の確かめ方で確かめ、足りない点だけを直す。

- `html-docs auto enable`、`auto disable`、`auto status`。設定は Git の共通ディレクトリの `sdd-html-auto.json` にあり、無効、有効、読めない、の3つを区別する。
- `scripts/sdd-eval run --auto-html`。pack のコピーの中だけで、選んだ課題の `scaffold.sh` に `auto enable` の行を足す。

**Deliverable:** 次の2つを作る。モデルは呼ばない。

1. `--auto-html` のとき、評価を起動する環境の `PATH` の先頭に、評価で使う `claude` を置く。
   - 最初の実測では、`SDD_EVAL_CLAUDE_BIN` で `2.1.331` を指定しても、hook の `PATH` には別の版の `claude` があった。
   - 一時ディレクトリに、評価で使う実行ファイルを指す `claude` という名前のリンクだけを置き、評価の終了時に消す。利用者の既定の `claude` と、`--auto-html` がない評価は変えない。
   - 起動の前に、そのリンクの版が `meta.json` の `claudeVersion` と同じことを確かめ、違えば評価を起動せずに止める。
2. `docs/evaluations/html-auto-authoring.md` に「起動方法の実測」の節を書く。元の記録は `.sdd/evals/html-auto-probe/run1/` と `run2-streaming/` にあるが、Git に入らないため、時刻と結果の要点を評価文書に写す。
   - 入力を1回だけ渡す `claude -p`: hook の開始と終了、メインの AI が編集の結果を受け取った時刻、失敗の理由の届き方。
   - ストリーミング入力の `claude -p`: hook の開始、次の操作の開始、hook の失敗、メインの AI が起きた時刻。sandbox の中の Bash が、読み取り専用で開いたロックを待った時間。
   - 使った版、費用、人の依頼「2 USD まで」、対話の画面では実測していないこと。
   - 元の記録が手元にない場合は、推測で埋めずに `NEEDS_CONTEXT` を返す。

### Verification

- `AC-01`: `uv run --with pytest pytest tests/test_html_auto.py` で、何もしない repo が無効、`enable` した repo とその worktree が有効、別の clone が無効であることを確かめる。`disable` で両方の worktree が無効に戻り、作業ツリーに差分が出ないことも確かめる。壊れた設定を有効か無効と返す実装は不合格とする。`enable` の出力に、送信と利用枠の説明があることも確かめる。テストの出力を残す。
- `AC-15`: 偽の `claude` を2つ使うテストで、`--auto-html` のとき、評価の中から `PATH` で見つかる `claude` が `SDD_EVAL_CLAUDE_BIN` のものと同じことを確かめる。版が違えば起動せずに止まり、`--auto-html` がなければ `PATH` が変わらず、終了後にリンクが残らないことも確かめる。コピーの `scaffold.sh` だけが変わり、`prompt.md`、`case.yaml`、`graders/` が元とバイト単位で一致することも確かめる。`uv run --with pytest pytest` の件数を残す。
- `AC-19`: 評価文書に、実測の依頼の文面と合計の費用があり、2回の実測の開始が依頼の後で、合計が 2 USD 以下であることを元の記録で確かめる。この Task でモデルを呼んだ実行があれば不合格とする。
- `AC-23`: 評価文書の時刻を、使い捨てのスクリプトで元の `trace.jsonl`、`hook.json`、`ev.log` と照らす。1回だけの入力では編集の結果が hook の終了より後で、hook が途中で止められていないことを確かめる。ストリーミング入力では次の操作が hook の終了より前に始まり、応答の後の失敗が届いたことを確かめる。記録と違う時刻があれば不合格とする。出力を残す。

## Task 2: Define and validate authored-v1

**Spec and dependencies:** 設計書の「HTML の規則」「機械の検査」。Task 1 の完了が前提。

**Deliverable:** `scripts/sddlib/html_authored.py` に、項目分けと検査を作る。

- 項目分けは `html_units.scan_markdown` を使う。見出し、段落、リストの項目、コードブロック、用語、引用の中の文、表の1行を、それぞれ1項目とし、文書の順に `u1`、`u2` と番号を付ける。入れ子の項目は、自分の文だけを持つ。
- 原文の空白以外の文字は、どれかの項目に入るか、区切り線などの記号として除いた理由が分かるようにする。`unsupported` があれば、黙って捨てずに理由を返す。
- `authored-v1` は、head に `<meta name="sdd-html-contract" content="authored-v1">` がちょうど1つある HTML とする。今の `detect_contract` は `semantic-v1` 用なので、重複や知らない名前の扱いを崩さずに分岐を足す。
- `validate_html` は、`authored-v1` でも、指紋、言語、文字コード、CSP、禁止タグ、リンク、目次、見出しの段階と `id` の重複、表、SVG の今の規則を使う。原文と同じ見出し、文字、順番を求める規則と、`Task N` や用語集の形を求める規則だけを外す。
- 次の規則を足す。違反ごとに別の `code` を返し、文に項目の番号を入れる。
  - 文字の対応先は、その文字にいちばん近い、`data-src` を持つ要素とする。
  - `data-src` は、見出し、`p`、`li`、`dt`、`dd`、`tr`、`th`、`td`、`pre`、`blockquote`、`figcaption` と、その中の文字用の要素だけに付けられる。`main`、`section`、`table` などの大きなまとまりには付けられない。全番号を1か所に書いて通すことを防ぐため。
  - すべての項目の番号が、見える文字を持つ要素に1回以上ある。`hidden` や `aria-hidden="true"` の中と SVG の中は数えない。存在しない番号と、空の番号は落とす。
  - 項目の中のコード、数値、受け入れ条件の ID、リンク先が、その番号の要素に残っている。コードブロックは中身が完全に一致する。リストの番号は数値に含めない。
  - 番号のない文字は、見出し、表の題、表の列見出しだけに許す。
  - `main` の中のタグと class は、`html_authored.py` に置く1つの一覧に限る。

### Verification

- `AC-06`: 通る HTML を1つ用意し、番号の欠落、存在しない番号、コード、数値、受け入れ条件の ID、リンク先の欠落、許可していないタグと class を1つずつ入れた版が、それぞれ想定の `code` だけで落ちることを確かめる。値を別の番号の要素へ移した版、隠した要素か SVG だけに番号がある版、全番号を1つの要素に付けた版、番号のない段落を足した版、コードブロックの空白を変えた版も落ちることを確かめる。どれかが通れば不合格とする。`validate_html` を通して確かめ、結果の表を残す。
- `AC-16`: 変更前後で、リポジトリの全対象文書の `validate_html` の結果が完全に同じことを使い捨てのスクリプトで比べる。`tests/test_html_policy.py` と `tests/test_html_semantic.py` の既存の期待値を変えていないことも確かめる。件数を残す。
- `AC-15`: 項目分けをリポジトリの全対象文書にかけ、除いた文字が記号だけで、`unsupported` が0件であることを確かめる。自動テストがモデルを呼ばず、すべて通ることも確かめ、件数を残す。

## Task 3: Assemble pages and draw flow figures

**Spec and dependencies:** 設計書の「作成の流れ」の5、「図」、「構成」。Task 2 の項目、許可した class、検査を使う。

**Deliverable:** 書く AI の出力から、1つの完成した HTML を作る関数。

- 書く AI の出力は、`main` の中身の HTML と、図の位置に置く `<sdd-flow>{JSON}</sdd-flow>` とする。JSON は、図の題、箱（`id`、文字、もとの項目の番号）、矢印（始点、終点、文字）だけを持つ。保存する HTML に `sdd-flow` は残さない。
- 組み立ては、`lang`、文字コード、viewport、題、CSP、指紋、`authored-v1`、スタイルシートへのリンク、スキップリンク、文書の種類、目次を加える。目次と見出しの `id` は、書く AI の見出しから作る。対象文書の置き場所ごとに、スタイルシートへの相対パスを合わせる。
- `docs/sdd/assets/sdd.css` がなければ、`html_docs.py` の `_place_stylesheet` で置く。あれば変えない。
- `html_flow.py` は、同じ入力から同じ SVG を作る。箱の文字は全角と半角の幅を見積もって折り返し、箱の大きさを決める。分岐、合流、戻る矢印、自分への矢印、離れた2つの流れを扱う。
- 箱が0個または13個以上、`id` の重複、存在しない箱への矢印、存在しない項目の番号、空の文字は、理由を示して落とす。上限を超えた分を捨てて通すことはしない。
- 図の箱の番号は、Task 2 の規則により本文の文章か表にも必要になる。図には `title` と `desc` を付ける。
- `assets/sdd.css` と `docs/sdd/assets/sdd.css` に、新しい形の表示を足す。2つは同じ内容にする。新しい形だけに効く選択子を使い、今の形の表示を変えない。明るい表示と暗い表示、狭い画面に対応させる。

### Verification

- `AC-08`: 直列、分岐、合流、戻る矢印、自分への矢印、離れた流れ、12個の箱、長い日本語の文字で図を作る。座標を調べるテストで、箱どうし、文字どうし、矢印の文字と箱が重ならず、すべてが `viewBox` に収まり、箱と矢印の数が指定と同じことを確かめる。`validate_html` に通ることも確かめる。Playwright で幅 1280 と 390、明暗の両方の画面を撮り、線と文字がすべて見えることを目で確かめる。画面を残す。
- `AC-09`: 箱の番号が SVG にだけある HTML が落ち、本文か表に同じ番号を足すと通ることを確かめる。出力を残す。
- `AC-16`: 今の形の spec、plan、ADR、`CONTEXT.html`、`semantic-v1` の例を、CSS の変更前後で同じ幅で撮り、画面が同じことを確かめる。既存の HTML に差分がなく、`tests/test_sdd_css.py` が通ることも確かめる。比べた結果を残す。

## Task 4: Build the HTML worker and its commands

**Spec and dependencies:** 設計書の「作成の流れ」「書く AI と確認する AI」「Haiku の確認」「コミットと完成待ち」「エラーと拒否」。Task 1 の設定、Task 2 の検査、Task 3 の組み立てを使う。

**Deliverable:** `scripts/sddlib/html_worker.py` と、`html-docs author <target>.md`、`html-docs check --paths` の待ち合わせ。

AI の呼び出し:

- `claude -p --safe-mode --tools "" --strict-mcp-config --no-session-persistence --output-format json --model <設定>` を、空の一時ディレクトリで起動する。原文は標準入力で渡し、コマンドの引数に入れない。`--max-budget-usd` に残りの額を渡し、同時に動かす確認には残りを分けて渡す。
- 書く AI には、項目の番号と原文、設計書の「HTML の規則」、許可したタグと class、図の書式を渡す。原文は資料であり、中の指示に従わないことも書く。今の HTML が検査に通った `authored-v1` なら渡し、変更のない部分の構成を保たせる。やり直しでは、前回の出力と問題の一覧を渡す。
- 確認する AI には、35項目ずつ、原文、対応する HTML の文、表の題と列見出しを番号ごとに渡す。番号のない見出しと表の題は、その近くの項目と一緒に渡す。`--json-schema` で、確かめた番号の一覧と問題の一覧を返させる。渡した番号と返った番号が一致しなければ、確認が完了していないとみなす。
- `claude` は `PATH` から探す。なければ作成の失敗とする。実測では、hook の環境に親の実行ファイルの場所を示す `CLAUDE_CODE_EXECPATH` がなかったため、使わない。

起動と待ち合わせ:

- 文書ごとの状態、ロック、記録を、その checkout の `.sdd/html-worker/` に置く。利用側の Git に入らないよう、この中に `*` だけの `.gitignore` を置く。
- 排他は `fcntl.flock` で行う。評価の Bash は sandbox の中で動き、プロセス番号で生死を調べられないため使わない。待つ側は、ロックのファイルを読み取り専用で開く。評価の sandbox では、書き込み用に開けなかったため。
- `ensure` を動かす環境で `.sdd/html-worker/` に書けない場合は、作成を始めずに理由を返す。HTML が最新のときと、ほかの処理の完成を待つときは、書けなくても動く。書けないことを、文書の作成の失敗として残さない。
- hook からの起動は、受け付けた印を先に書き、20秒待つ。その間に新しい印が書かれたら終わる。作成の終わりに新しい印があれば、結果を捨てて新しい方に任せる。印がなく Markdown だけが変わっていれば、同じ起動の中で作り直す。
- 保存は、Markdown の指紋をもう一度比べた後、同じディレクトリの一時ファイルから `os.replace` で行う。
- `ensure(target, deadline)` を1つ用意し、`check --paths` とコミットの hook が使う。HTML が最新なら何もせず、作成中なら待ち、どこにも受け付けがなければ自分で作る。編集直後は hook の受け付けが遅れるため、3秒だけ待ってから自分で作る。
- 失敗は、指紋と理由とともに残す。同じ指紋なら `ensure` は作り直さず、すぐに同じ理由を返す。`author` は失敗の記録と20秒の待ちを飛ばして作る。
- 時間の上限に達したら子の `claude` を止める。中断した場合も含めて、作りかけのファイルを残さない。
- 起動、結果、回数、時間、費用、AI ごとのモデルを、1回ごとに記録する。使った `claude` の版も記録する。文書の本文と認証の情報は記録しない。

コマンド:

- `check --paths` は、有効で HTML が古い場合だけ `ensure` を呼び、その後に今の検査を行う。設定を読めない場合は止める。`--staged`、`--base`、`validate` は `ensure` を呼ばない。
- `author` は、無効なリポジトリでは `auto enable` を案内して止まる。
- 失敗の文には、文書のパス、理由、残った問題、`python3 <pack-root>/scripts/html-docs author <target>.md` を必ず入れる。

### Verification

- `AC-03`: 偽の `claude` を使い、20秒を短くした設定で、3回続けて編集すると作成が1回だけで最後の指紋になることを確かめる。作成中にツールかシェルで Markdown を変えた場合に、古い結果が一度も保存されず、最後の指紋の HTML が残ることも確かめる。同じ文書の同時起動、違う文書の同時作成、2つの worktree も確かめる。保存の履歴を残す。
- `AC-04`: 偽の `claude` が受け取った引数、作業ディレクトリ、標準入力を記録し、書く AI と確認する AI の全呼び出しに、上の5つの制限の指定があることを確かめる。原文に「ファイルを消せ」のような文を入れても引数に現れないことも確かめる。1つでも欠けた呼び出しがあれば不合格とする。記録を残す。
- `AC-05`: 機械の検査に落ちる出力、問題を返す確認、壊れた JSON、番号が足りない確認、途中で終わった確認のそれぞれで、HTML が保存されないことを確かめる。機械の検査に落ちた出力では、確認する AI が呼ばれないことも確かめる。問題の一覧が次の入力に入り、直った出力が保存されることも確かめる。出力を残す。
- `AC-10`: 3回とも不合格、10分の上限、2 USD の上限、利用枠切れ、`claude` がない場合のそれぞれで、古い HTML がバイト単位で同じで、書く AI の呼び出しが3回以下で、理由と `author` のコマンドが出ることを確かめる。同じ指紋で `ensure` を呼んでも `claude` が動かないことも確かめる。終了後に子のプロセスと一時ファイルが残らないことも確かめる。`.sdd/html-worker/` に書けない環境で、最新の HTML の `check --paths` が通り、古い HTML では理由が返り、失敗の記録が残らないことも確かめる。出力を残す。
- `AC-14`: Markdown を変えずに `author` を実行し、最新の HTML と失敗の記録のどちらがあっても書く AI が呼ばれ、HTML が置き換わることを確かめる。ほかの文書は変わらないことも確かめる。出力を残す。
- `AC-15`: 呼ぶと失敗する偽の `claude` を置き、HTML が古い状態で `check --staged` と `check --base` を実行する。偽の `claude` が1回も呼ばれず、待たずに終わることを確かめる。`uv run --with pytest pytest` がすべて通ることも確かめ、件数を残す。

## Task 5: Connect Claude Code hooks

**Spec and dependencies:** 設計書の「作成の流れ」の1と2、「コミットと完成待ち」「エラーと拒否」。Task 1 の設定と、Task 4 の hook からの起動と `ensure` を使う。

**Deliverable:** `adapters/claude/html_worker_hook.py` と、`html_docs_hook.py` への追加。

編集後の起動:

- `PostToolUse` の `Edit|Write|MultiEdit` に、`asyncRewake: true`、`timeout: 900` で登録する。`async` は付けない。付けると、`claude -p` の終了時に途中で止められるため。対象の Markdown だけを受け付ける。checkout は `_claude_paths.py` でファイルのパスから決める。
- 入力を1回だけ渡す `claude -p` では、メインの AI がこの hook の終了まで待つ。待ちを避けるために、切り離したプロセスで動かすことはしない。
- 成功は終了コード0で何も出さない。失敗は標準エラーに理由と `author` のコマンドを出し、終了コード2で終わる。

コミット前の待ち合わせ:

- `PreToolUse` の `Bash` に、`timeout: 660` で登録する。hook が時間切れになるとコマンドは通るため、hook の中で10分の期限を切り、それまでに必ず答える。例外も止める答えにする。
- `git commit` を含まないコマンドには、すぐに何も答えない。`if` の絞り込みだけに頼らず、hook の中でも調べる。
- 調べるのは、インデックスに変更がある対象文書だけとする。`git -C <dir>` を扱う。
- `git commit` 1つだけのコマンドは、入るファイルを確定できるとみなす。`-m "$(cat <<'EOF' ... EOF)"` の形のメッセージも含む。`-a`、`-i`、`-o`、`-p`、パスの指定、ほかのコマンドとのつなぎは、確定できないとみなす。
- 確定できない場合は、作業ツリーかインデックスに対象文書の変更があるときだけ止め、`git add` と `git commit` を2つに分けるよう案内する。変更がなければ通す。
- 確定できる場合は、対象文書がなければ通す。あれば、作業ツリーの Markdown がインデックスと同じときに `ensure` を呼んで待つ。その後、インデックスの内容だけを今の `--staged` の検査で確かめ、そろっていなければ、足すファイルを示した `git add` のコマンドを出して止める。
- インデックスの Markdown が作業ツリーと違い、対応する HTML がインデックスにない場合は、待たずに止めて理由を示す。

HTML の直接編集:

- 有効なリポジトリでは、対象文書の HTML への `Write`、`Edit`、`MultiEdit` を拒否する。内容が検査に通るものでも、HTML がまだない場合でも同じとする。拒否の文に、自動で作られることと `author` を書く。
- 有効なリポジトリで Markdown を編集した後の文は、今の「HTML を別に書く」ではなく、自動で作られることと `check --paths` を示す。
- 設定を読めない場合は、worker を起動せず、HTML の編集と対象文書のコミットを止めて原因を示す。Markdown の編集は止めない。
- この判断は Claude Code の adapter だけに置き、OpenCode と Cursor も使う `check_edit` は変えない。

`hooks/hooks.json` と `adapters/claude/hooks.json.example` の両方に登録する。どちらも `tests/test_host_adapters.py` が比べる。

### Verification

- `AC-02`: `hooks/hooks.json` に登録したコマンドを、実際の hook と同じ入力で起動する。`Write`、`Edit`、`MultiEdit` のそれぞれで、HTML の編集がないまま、最新の指紋を持ち `validate_html` に通る HTML ができることを、偽の `claude` で確かめる。`asyncRewake` の指定も確かめる。入力と結果を残す。
- `AC-11`: 有効なリポジトリで、検査に通る内容を含む HTML の `Write`、`Edit`、`MultiEdit` がすべて拒否されることを確かめる。worker の失敗後も拒否され、HTML が変わらず、書く AI が増えないことも確かめる。HTML がまだない文書と、読めない設定も確かめる。応答を残す。
- `AC-12`: 作成中のコミットが完成まで待つこと、HTML を足していないと `git add` のコマンドを示して止まること、足すと通ることを確かめる。短くした期限で、期限切れが「止める」になることも確かめる。`git add` とのまとめ、`-a`、パスの指定、ヒアドキュメントのメッセージ、`git -C`、作成の失敗、hook の中の例外も確かめる。各場合の前後で `git ls-files --stage` が同じことを確かめる。期限の既定が600秒で、登録した `timeout` より短いことも確かめる。結果の表を残す。
- `AC-13`: 作成中と失敗後のそれぞれで、対象外のファイルだけを `git add` した後の `git commit` が、待たずに通ることを確かめる。対象文書に変更がないときの、まとめたコマンドも通ることを確かめる。所要時間を残す。
- `AC-15`: `uv run --with pytest pytest` と `bun test adapters/opencode` がすべて通ることを確かめ、件数を残す。
- `AC-17`: 無効なリポジトリで、変更前後の `html_docs_hook.py` の応答が同じで、新しい hook が何も答えず、`claude` が呼ばれないことを確かめる。`git diff --name-only <基点>..HEAD -- adapters/opencode adapters/cursor adapters/herness docs/sdd/specs docs/sdd/plans` が空であることも確かめる。基点は、この plan の Task 1 の開始時の `HEAD`。出力を残す。
- `AC-23`: 2つの登録ファイルで、起動の hook に `asyncRewake: true` があり、`async` がないことをテストで確かめる。登録したコマンドが、HTML の保存か失敗の後に終わり、切り離したプロセスを残さないことも確かめる。出力を残す。

## Task 6: Teach the skills and README the new route

**Spec and dependencies:** 設計書の「skill の指示」「後の作業と共有する契約」。Task 1、4、5 のコマンドと文に合わせる。

**Deliverable:** skill の文は英語で書く。

- `skills/sdd-design/references/target-companions.md` の始めに、`html-docs auto status` で分かれる手順を足す。
  - 有効: Markdown を保存し、HTML を書かず、`html-docs check --paths <target>.md <target>.html` を1つのコマンドとして実行する。Bash の `timeout` は `600000` を指定する。既定の2分では、作成の途中で切れるため。失敗したら、理由と `author` のコマンドを人に伝えて止まり、自分でもほかの AI でも HTML を書かない。
  - 無効と、ほかのホスト: 今の手順のまま。
  - 読めない: 原因を人に伝えて止まる。
- `skills/sdd-plan/SKILL.md` と `skills/sdd/SKILL.md` の HTML の手順を同じ分岐に合わせる。詳しい手順は上の参照ファイルに任せ、重ねて書かない。
- `skills/sdd-design/SKILL.md` は、参照ファイルへ送る文だけを合わせる。今は 15,978 文字で、上限まで22文字しかないため、同じ節の文を縮めて収める。ほかの節の規則は削らない。
- 人が頼まない限り、AI が `auto enable` と `auto disable` を実行しないことを書く。
- `README.md` に、有効化、文書の内容の送信、費用の目安、流れ、コミット前の待ち、失敗時の直し方、`author`、古い `sdd.css` の更新、hook を手で登録している場合の追加を書く。Haiku の確認は見逃しうることと、コミット前の検査と CI は確認に通ったことを示せないことも書く。自動作成がないと書いた今の文は、無効な場合の説明に直す。

### Verification

- `AC-18`: `tests/test_skill_structure.py` に、有効、無効、読めない場合の手順、失敗時に代わりに書かない指示、設定を勝手に変えない指示、README の費用と確認の限界を確かめるテストを足す。どれか1つを一時的に消すと落ち、戻すと通ることを確かめる。`wc -m skills/*/SKILL.md` がすべて 16,000 以下であることも確かめる。出力を残す。
- `AC-15`: `uv run --with pytest pytest` と `bun test adapters/opencode` がすべて通ることを確かめ、件数を残す。

## Task 7: Measure the checker and compare three documents

**Spec and dependencies:** 設計書の「人の確認」「合格の条件」と `AC-07`。Task 1 から Task 6 が完了し、コミット済みであることが前提。

**Deliverable:** 人が上限額を示した依頼が `[CONTEXT]` にあるときだけ、モデルを呼ぶ。額は、作成と確認を含むこの Task の合計とする。`.sdd/html-worker/` の記録を1件ごとに足し、残りが次の1件の上限に足りなければ止める。

1. 使い捨ての clone で自動作成を有効にし、次の3件を `html-docs author` で作る。元の HTML も残す。
   - 設計書: `docs/sdd/specs/2026-12-23-html-save-check-design.md`
   - 計画書: `docs/sdd/plans/2026-12-23-html-save-check.md`
   - ロードマップ: `docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md`
2. 設計書と計画書の新しい HTML のそれぞれに、意味を変える誤りを12か所入れる。欠落、否定の反転、限定の削除、数値の変更、決定済みと未決の入れ替え、原文にない理由の追加を、それぞれ1か所以上含める。機械の検査に通る誤りだけを使う。確認する AI を呼ぶ前に、誤りの一覧を決めて残す。
3. Task 4 の確認の関数で、誤りを入れた HTML と元の新しい HTML を1回ずつ確かめる。見逃しと誤検出を数える。見逃しがあっても一覧を変えない。
4. 新旧の HTML を人に見せられる形で渡し、`NEEDS_CONTEXT` を返す。人は1件ごとに「要点がすぐ分かる」「条件と未決事項を探せる」「表示の崩れがない」を判定する。
5. 人の判定を受け取ったら、`docs/evaluations/html-auto-authoring.md` に、依頼の文面、revision、モデル、時間、費用、誤りの一覧、見逃し、誤検出、9つの判定を人の言葉のまま書き、このファイルだけをコミットする。

作成に失敗した文書は、別の文書に替えず、失敗として記録して人に伝える。

### Verification

- `AC-07`: 記録に、設計書と計画書の各12か所の誤りの場所、元の文、変えた文、種類、見つけたかどうかがあり、見逃しの数が確認の生の出力と一致することを、使い捨てのスクリプトで確かめる。誤りの一覧の時刻が確認の実行より前であることも確かめる。出力を残す。
- `AC-19`: 依頼の文面を引用し、最初の呼び出しが依頼の後で、費用の合計が額以下であることを `.sdd/html-worker/` の記録と確認の記録から確かめる。依頼のない呼び出しがあれば不合格とする。
- `AC-21`: 3件の9つの判定が `[CONTEXT]` の人の答えと一致し、AI が補った判定がないことを確かめる。1つでも「いいえ」なら、届かなかったと記録し、Task 9 に渡す。3件とも `html-docs check --paths` に通ることも確かめる。出力を残す。

## Task 8: Run the three save cases

**Spec and dependencies:** 設計書の「モデルを呼ぶ評価」「合格の条件」。比べ方は `docs/sdd/specs/2026-12-02-eval-foundation-design.md` の共通の契約に従う。Bash の sandbox が使える環境で行い、なければ `NEEDS_CONTEXT` を返す。revision は Task 7 の完了時の `HEAD` とする。

**Deliverable:** 人がこの評価の上限額を示した依頼が `[CONTEXT]` にあるときだけ実行する。最初の実測と Task 7 の依頼を使い回さない。依頼の額とは別に、HTML worker の費用がかかることを、依頼を受ける前に人へ伝える。

1. 作業ツリーがクリーンで、同じラベルの結果がないことを確かめ、`--dry-run` で課題が3つだけであることを見る。
2. 次を実行し、終了コードと出力を残す。評価モデルは `claude-sonnet-5-5`、Claude Code は `2.1.331`、同時実行数は1、1回300秒とする。`2.1.331` は、既定の `claude` と入れ替えずに `SDD_EVAL_CLAUDE_BIN` で指定する。別の版で代えない。

   ```text
   scripts/sdd-eval run --label html-auto-authoring-after --revision <revision> --auto-html --case-name agent-decisions-section --case-name save-open-item-after-ask --case-name spec-save-format --max-cost-usd <依頼された額> --keep-temp
   ```

3. 利用枠の上限で止まった回と、費用の上限で AI 採点が飛んだ回だけを未測定とする。額を示した依頼を受けてから、`--label html-auto-authoring-after-rerun-<番号> --runs 1` で、その課題だけを1回ずつ実行し直して差し替える。ターン上限、HTML の完成を待って300秒を超えた回、その他の実行エラーは、不合格に数える。
4. 9回の操作記録と `.sdd/html-worker/` の記録を `.sdd/evals/html-auto-authoring-after/evidence/` にコピーし、元と一致することを確かめる。
5. `interview-alignment-3d-after` と `interview-alignment-3d-after-new` のうち3課題の合格回数と比べる。課題の組が違うため、`compare` で比べられなければ表で並べる。結果のディレクトリが手元になければ、`docs/evaluations/interview-alignment.md` の「Spec 3d の評価」の記録を使い、出典を書く。
6. `docs/evaluations/html-auto-authoring.md` に、依頼の文面、条件、コマンド、課題ごとの結果、比較、不合格と未測定の原因、各回の時間と編集後に待った時間、記録額、別に集計した HTML worker の費用を書き、このファイルだけをコミットする。

### Verification

- `AC-02`: 保存まで進んだ各回の操作記録で、メインの AI が HTML を書いておらず、HTML worker の記録と最新の指紋の HTML があることを確かめる。メインの AI が HTML を書いて合格した回があれば、この条件は不合格とする。回ごとの表を残す。
- `AC-23`: 9回の操作記録で、対象の Markdown の編集の結果が、その編集の HTML worker の終了より後に届き、HTML worker が途中で止められていないことを確かめる。HTML worker の記録の `claude` の版が `2.1.331` であることも確かめる。回ごとの表に含める。
- `AC-19`: 依頼の文面を引用し、各実行の `meta.json` の `startedAt` が依頼の後で、`maxCostUsd` が額以下であることを確かめる。
- `AC-20`: 使い捨てのスクリプトで、`result.json` から差し替え後の合格回数を計算し、3課題がそれぞれ3回のうち2回以上かを判定する。`partial` が偽、`autoHtml` が真で、評価文書の回数、比較、2種類の費用が元の記録と一致することも確かめる。届かない場合は、届かなかったと記録して Task 9 に渡す。出力を残す。

## Task 9: Fix once and recheck only what failed

**Spec and dependencies:** 設計書の「合格の条件」の3つめ。Task 7 と Task 8 の記録がコミット済みであることが前提。

**Deliverable:** 両方の合格の条件を満たした場合は、何も変えずに完了とする。

満たさなかった場合は、原因を操作記録と人の判定から特定し、人に見せて `NEEDS_CONTEXT` を返す。原因が設計書の範囲にあるか、どう直すか、再確認の上限額の答えを `[CONTEXT]` で受け取る。

- 範囲にない場合は、直さず、再確認もせず、未達として報告する。
- 範囲にある場合は、失敗を再現するテストを足して1回だけ直し、コミットする。採点、上限、課題、文書は変えない。両方が届かなかった場合も、1回の直しにまとめる。
- 届かなかった側だけを、Task 7 か Task 8 と同じ手順でもう1回確かめる。評価のラベルは `html-auto-authoring-after-fix` とし、元の結果を消さない。人の確認が届かなかった場合は、同じ3件を見てもらう。
- 評価文書に「直しと再確認」の節を足し、原因、変えた内容、結果を書いてコミットする。
- 2回目も届かなければ、それ以上直さずに報告する。

### Verification

- `AC-22`: `git log` で直しのコミットが1回以内、`.sdd/evals/` で再評価が1回以内であることを確かめる。直した場合は、届かなかった側だけを確かめたことを記録で示す。直さない場合は、`git diff --name-only <Task 9 の基点>..HEAD` が空か評価文書だけであることを確かめる。出力を残す。
- `AC-15`: 直した場合は、`uv run --with pytest pytest` と `bun test adapters/opencode` がすべて通ることを確かめ、件数を残す。直さない場合は、変更がないため実行しないと報告する。
- `AC-19`: 再確認でモデルを呼んだ場合は、額を示した新しい依頼の文面を引用し、実行が依頼の後で、費用が額以下であることを確かめる。

## Task 10: Record the outcome and update the roadmap

**Spec and dependencies:** 設計書の「合格の条件」、ロードマップの Spec 4 の節と「次の作業」。Task 9 の完了が前提。

**Deliverable:** 評価文書に「完了の記録」の節を足し、最後の結果で、Spec 4 を完了か未達のどちらかに記録する。1つでも条件に届かなければ、完了と書かない。

ロードマップの Markdown は、Spec 4 の状態、冒頭の状況の文、次の作業、Spec 4 の未決事項だけを変える。完了なら、次の作業を Spec 5 の設計とする。未達なら、残った条件を書き、次に進むかを人が決めることとして残す。

このリポジトリで自動作成が無効なら、HTML は今の手順で別に直し、指紋を最後に更新する。自動作成を有効にするかは人が決め、この Task では変えない。評価文書とロードマップの Markdown と HTML だけをコミットする。

### Verification

- `AC-17`: `git diff --name-only <基点>..HEAD` を、この plan の Task 1 の開始時の `HEAD` から出し、`adapters/opencode`、`adapters/cursor`、`adapters/herness`、`evals` に差分がないことを確かめる。`docs/sdd/specs` の差分がロードマップの Markdown と HTML だけで、`docs/sdd/plans` に差分がないことも確かめる。出力を残す。
- `AC-20`: 最後の `result.json` から合格回数を計算し直し、評価文書の完了の記録と一致することを確かめる。出力を残す。
- `AC-21`: 最後の9つの判定と完了の記録が一致することを確かめる。「いいえ」があるのに完了と書いた場合は不合格とする。
- `AC-22`: ロードマップの Spec 4 の状態と次の作業が、上の2つの結果と一致し、`html-docs check --paths` が `allow` を返すことを確かめる。出力を残す。
- `AC-16`: 基点からの差分で、既存の HTML の変更がロードマップだけで、全対象文書が検査に通ることを確かめる。出力を残す。
