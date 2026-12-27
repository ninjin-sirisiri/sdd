# Design Mockup Preview Implementation Plan

**Goal:** `sdd-design` の面談中に、見た目に関わる選択を、PC ではブラウザ、クラウドでは Claude アプリ内の画面案を見て決められるようにする。

**Architecture:** 新しい実行ファイル `scripts/design-mockup` が、画面案の置き場の用意、外部参照の検査、ローカルサーバーの起動と停止を受け持つ。面談での手順は `skills/sdd-design/references/design-mockups.md` に書き、`skills/sdd-design/SKILL.md` は使う条件と参照だけを持つ。クラウドではサーバーを使わず、同じファイルをホストのファイル表示機能で見せる。

**Tech Stack:** Python 3.11+ の標準ライブラリ、Markdown の skill、pytest、確認用に導入済みの Playwright と Chromium。

**Spec:** `docs/sdd/specs/2026-12-27-design-mockup-preview-design.md`

## Global Constraints

- 対象外: 実装後のアプリの起動や確認、画面上のクリックによる選択、画面案のインターネットへの公開。
- 画面案を見せただけでは合意としない。文章での説明や、人が開けない URL の提示で、画面案の表示を済ませたことにしない。
- 画面案を使うかは、見た目を決める質問が初めて出たときに1回だけ聞く。
- サーバーは Python の標準機能だけで作る。
- 接続は同じ PC からだけ受け付け、画面案以外のファイルは見せない。
- 空いているポートを自動で選ぶ。
- 設計の終了時にサーバーを止め、止め忘れても30分使わなければ自動で止まる。
- 画面案は1つの HTML で完結させ、外部の画像や部品を読み込まない。
- 検討中の案は `.sdd/`、選んだ案は `docs/sdd/mockups/` に置く。選ばれなかった画面案は Git に入れない。
- `skills/sdd-design/SKILL.md` は16,000字以内に収める。
- 最初の設計書 `docs/superpowers/specs/2026-08-28-sdd-framework-design.md` を変更しない。
- 承認済みの設計書とこの plan を変えない。

## File Structure

- `scripts/design-mockup`: 薄い入口（新規、Task 1）
- `scripts/sddlib/design_mockup.py`: 置き場、検査、サーバー（新規、Task 1）
- `tests/test_design_mockup.py`: 上のテスト（新規、Task 1）
- `.claude-plugin/plugin.json`: バージョン（Task 1）
- `skills/sdd-design/references/design-mockups.md`: 面談での手順（新規、Task 2）
- `skills/sdd-design/SKILL.md`、`skills/sdd-design/references/interview-practice.md`: 使う条件と参照（Task 2）
- `tests/test_design_mockup_skill.py`: 手順の文面のテスト（新規、Task 2）
- `README.md`: 使い方（Task 2）
- `docs/evaluations/design-mockup-preview.md`: 実際の表示を確かめた記録（新規、Task 3）

skill の文章は英語、評価の文書は日本語で書く。どの Task も `scripts/sdd-eval run` を実行しない。

## Task 1: Serve design mockups from a local command

**Spec and dependencies:** 設計書の「構成要素」「見せ方」の PC、「保存と終了」、「Agent decisions」。前の Task への依存はない。

**Deliverable:** `scripts/design-mockup`、`scripts/sddlib/design_mockup.py`、`tests/test_design_mockup.py`、`.claude-plugin/plugin.json`。

`scripts/design-mockup` は `scripts/sdd-ledger` と同じ形の入口にし、実行権限を付ける。使う側のリポジトリの中で実行し、次のサブコマンドを持つ。成功は終了コード 0、使い方や状態の誤りは 2、検査の不合格は 1 とし、理由を標準エラーに書く。

- `prepare <topic>`: `<checkout>/.sdd/mockups/<topic>/` を作り、その絶対パスを示す。`.sdd/mockups/.gitignore` に `*` を書く。使う側のリポジトリが `.sdd/` を除外していなくても、検討中の案が Git に入らないようにするため。`<topic>` は英小文字、数字、ハイフンだけを許し、`..` や `/` を拒否する。
- `check <file>`: 画面案が1つの HTML で完結しているかを調べる。要素の `src`、`srcset`、`poster`、`<link href>`、`<object data>`、SVG の `href` と `xlink:href`、CSS の `url()` と `@import`、`<meta http-equiv="refresh">`、`<iframe>`、`<base>`、`<form action>` にある外部や別ファイルへの参照を不合格にし、場所を示す。`data:` と、ページ内の `#...` は許す。スクリプト（`<script>` と `on*` 属性）も不合格にする。画面案は見るだけのもので、クラウドとの見た目の差と外部通信の原因になるため。
- `start <topic>`: サーバーを前面で動かす。起動したら `{"url": "http://127.0.0.1:<port>/", "topic": ..., "directory": ...}` を1行の JSON で標準出力に出し、すぐに flush する。同じ topic のサーバーが応答していれば、新しく起動せずにその URL を出して終わる。テスト用に `--idle-seconds`（既定 1800）を持つ。
- `stop <topic>`: そのサーバーを止める。動いていなければ、その旨を示して 0 で終わる。

サーバーの条件は次のとおりとする。

- `http.server` の `ThreadingHTTPServer` を `("127.0.0.1", 0)` で待ち受け、OS に空きポートを選ばせる。
- `Host` が `127.0.0.1:<port>` か `localhost:<port>` でない要求は 403 にする。外部のサイトが名前解決を使って読み取るのを防ぐため。
- 応答するのは、`/`（枠のページ）、`/mockup`（最新の画面案）、`/version`（最新の画面案を識別する値と、画面案の有無）と、停止用の要求だけにする。ほかはすべて 404 とし、ファイル一覧を出さない。URL からファイルのパスを作らない。
- 最新の画面案は、topic のディレクトリの直下にある `*.html` の通常ファイルのうち、更新時刻が最も新しいものとする。シンボリックリンクとサブディレクトリは対象にしない。識別する値には、ファイル名、更新時刻、大きさを使う。画面案がまだなければ、待っていることを枠のページに示す。
- `/` は `/mockup` を `<iframe sandbox>` に表示し、1秒ごとに `/version` を調べて、値が変わったら枠の中だけを読み直す。サーバーが止まったら「表示を終了しました。会話に戻ってください」と示す。
- `/mockup` の応答には `Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:; sandbox` を付ける。すべての応答に `Cache-Control: no-store` と `X-Content-Type-Options: nosniff` を付ける。
- 「使った」とみなすのは、`/` か `/mockup` を開いたときと、新しい画面案が保存されたときだけとする。`/version` の自動の確認は数えない。数えると、ページを開いたままにしただけで自動停止しなくなるため。
- 状態は topic のディレクトリの `server.json` に、ポートと無作為の合言葉を所有者だけが読める権限で記録する。停止は、合言葉を付けた要求で行い、プロセス番号では止めない。番号が別のプロセスに使い回されることがあるため。終了時に、自分が書いた `server.json` だけを消す。古い `server.json` が残っていて応答がなければ、消して新しく起動する。

`.claude-plugin/plugin.json` の `version` を `0.9.0` にする。`sdd-finish` で stacked PR を選ぶと、最初の PR のマージで `0.9.0` がリリースされるので、後の PR では版をさらに上げる必要がある。このことを完了の報告に書く。

### Verification

- `AC-07`: 起動中に別の画面案を保存し、`/version` の値が変わり、`/mockup` が新しい内容を返し、URL が変わらないことをテストする。枠のページに `/version` を調べて枠を読み直すスクリプトがあることも調べる。値が変わらないか古い内容が返れば不合格。実際のブラウザでの切り替えは Task 3 で確かめる。pytest の出力を残す。
- `AC-08`: テストで待ち受けアドレスが `127.0.0.1` であることを調べ、この環境のループバック以外の IPv4 アドレスへの同じポートの接続が拒否されることを確かめる。そのアドレスがなければ skip とし、報告に書く。異なる `Host` の要求が 403 になることも確かめる。接続できるか 403 以外なら不合格。
- `AC-09`: `/server.json`、`/../../README.md`、`%2e%2e` を使ったパス、同じディレクトリの HTML 以外のファイル、リポジトリ内のファイルを指す `*.html` のシンボリックリンクを試し、中身がどの応答にも含まれないことをテストする。目印の文字列が1つでも返れば不合格。パスを正規化しない `http.client` で要求する。
- `AC-10`: 2つの topic を同時に起動し、異なるポートで両方が応答することと、`start` にポートの指定がないことをテストする。
- `AC-11`: `--idle-seconds` を短くし、使わなければプロセスが終わること、`/version` だけを繰り返しても終わること、`/mockup` を開くか新しい画面案を保存すると延びることをテストする。`stop` でプロセスが終わり `server.json` が消えること、既定値が 1800 秒であることも確かめる。1つでも違えば不合格。設計の終了時に `stop` を呼ぶ手順は Task 2 で確かめる。
- `AC-12`: `scripts/sddlib/design_mockup.py` の import を `ast` で集め、`sys.stdlib_module_names` と `sddlib` 以外がないことをテストする。`python3 -S scripts/design-mockup --help` が終了コード 0 で終わることも確かめる。
- `AC-13`: `check` について、完結した HTML が合格し、上に挙げた参照の種類とスクリプトを1つずつ含む HTML がそれぞれ不合格になることをパラメーター化したテストで確かめる。`/mockup` の応答に上の Content-Security-Policy があることも調べる。
- `AC-14`: 新しい一時リポジトリで `.sdd/` を除外せずに `prepare` を実行し、画面案を置いて `git add -A` をした後も、`git ls-files` に `.sdd/mockups/` のファイルが1つもないことをテストする。

最後に `python3 -m pytest -q tests/test_design_mockup.py` と `python3 scripts/plugin-version --base origin/main` を実行し、出力を報告に残す。サーバーのテストは、失敗時も起動したプロセスを必ず止める。

## Task 2: Use mockups in the design interview

**Spec and dependencies:** 設計書の「面談での流れ」「見せ方」「保存と終了」「エラーの扱い」。Task 1 の `scripts/design-mockup` のサブコマンドを使う。

**Deliverable:** `skills/sdd-design/references/design-mockups.md`、`skills/sdd-design/SKILL.md`、`skills/sdd-design/references/interview-practice.md`、`tests/test_design_mockup_skill.py`、`README.md`。

`design-mockups.md` は次の節を、この見出しで置く。

- `## Offer once`: 見た目を決める質問が初めて出たときに、使うかを1つの質問として聞き、答えを待つ。画面案を作る時間と使用量がかかることを伝える。会話かその要約に、この設計ですでに聞いた記録があれば聞き直さない。断られたら、その設計では画面案を作らず文章で進める。人が後から自分で頼んだときは使う。
- `## Which questions`: 見た目を決める質問（配置、画面の構成、見た目の比較）でだけ使う。画面を持つ機能の話でも、保存期間や権限のような見た目に関係しない質問は、承諾後も文章で聞く。
- `## Author the mockup`: `prepare` で得た場所に、案を A、B のように名付けて1つの HTML に並べる。外部参照とスクリプトを使わない。見せる前に `check` を通す。製品のコードを変えない。
- `## Show it on the same computer`: `start` をバックグラウンドで実行し、出力の URL を会話に書く。直しは同じ場所に保存し、同じ URL で見てもらう。自動停止した後は `start` し直し、新しい URL を伝える。
- `## Show it in a cloud session`: `CLAUDE_CODE_REMOTE` が `true` ならクラウドとして扱う。同じファイルを、ホストのファイル表示機能（Claude Code では `SendUserFile` の `display: "render"`）で見せる。サーバーを起動せず、`localhost` や `127.0.0.1` の URL を示さない。直したら表示し直す。
- `## Wait for the answer`: 各案の違いを会話でも短く説明し、会話での回答を待つ。表示したこと、ページが開かれたこと、返事がないことを合意として扱わない。
- `## When it cannot be shown`: サーバーの起動失敗、人が URL を開けないという報告、表示機能がないか失敗した場合に、理由を伝え、文章で続けるかを聞いて待つ。黙って文章に切り替えない。
- `## Keep the chosen mockup`: 選ばれた案だけの HTML を作り、`check` を通して `docs/sdd/mockups/<spec-stem>.html` に保存する。画面が複数なら `<spec-stem>-<screen>.html` とする。設計書から相対リンクで参照し、設計書と一緒にコミットする。設計書を作らない小さな変更では、`docs/sdd/mockups/<topic>.html` に保存し、承認後の実装と一緒にコミットする。比較用の HTML と選ばれなかった案は `docs/` に写さない。設計書の保存の承認より前に `docs/sdd/mockups/` に書かない。
- `## Finish`: 設計が終わるとき、途中でやめるときも含めて `stop` を実行する。

`skills/sdd-design/SKILL.md` の `## Interview` に、見た目を決める最初の質問の前にこの参照を読むという1文と、`## Endings` に、表示を使った設計ではこの参照の `Keep the chosen mockup` と `Finish` に従うという1文を足す。現在15,988字なので、意味を変えずに重複した言い回しを短くして収める。規則を削って収めない。短くした箇所は、前後の文を報告に並べる。

`interview-practice.md` の `## Ungrillable and stop conditions` は、見た目の質問を spike か後の作業に回すと書いている。承諾された設計では、その前に画面案で決めると直し、上の指示と矛盾しないようにする。

`README.md` に「Design Mockups」の節を足し、始まり方、PC とクラウドの見せ方、残るファイル、自動停止を短く書く。

### Verification

- `AC-01`: `tests/test_design_mockup_skill.py` で、`SKILL.md` の `## Interview` に最初の見た目の質問の前に参照を読む指示があり、`## Offer once` に、初めて出たとき、1回だけ、答えを待つ、聞き直さないことがあるかを調べる。どれか1つを消した写しで不合格になることを確かめる。
- `AC-02`: 同じテストで、断られたら画面案を作らず文章で進めることを調べ、その文を消した写しで不合格になることを確かめる。文章を読み、断った後に画面案を作る読み方がないことも確かめ、根拠の文を報告に引用する。
- `AC-03`: 同じテストで、見た目に関係しない質問を承諾後も文章で聞くことと、その例を調べ、消した写しで不合格になることを確かめる。
- `AC-05`: 同じテストで、`## Show it in a cloud session` に、ホストの表示機能を使うこと、サーバーを起動しないこと、`localhost` の URL を示さないことがあるかを調べ、1つずつ消した写しで不合格になることを確かめる。実際の表示は Task 3 で確かめる。
- `AC-06`: 同じテストで、会話での回答を待つことと、表示や無回答を合意としないことを調べ、消した写しで不合格になることを確かめる。
- `AC-11`: 同じテストで、`## Finish` が途中でやめる場合も含めて `stop` を指示し、`SKILL.md` の `## Endings` がこの節を参照することを調べる。どちらかを消した写しで不合格になることを確かめる。
- `AC-13`: 同じテストで、見せる前と保存の前の両方に `check` を通す指示があることを調べ、片方を消した写しで不合格になることを確かめる。
- `AC-14`: 同じテストで、選ばれた案だけを `docs/sdd/mockups/` に置くこと、設計書からのリンク、選ばれなかった案を写さないことを調べ、1つずつ消した写しで不合格になることを確かめる。加えて一時リポジトリで、`docs/sdd/mockups/x.html` へのリンクを持つ設計書と HTML の対が `html-docs check` で allow になり、`docs/sdd/mockups/x.html` だけの変更が HTML の対の検査で拒否されないことをテストする。
- `AC-15`: 同じテストで、理由を伝えること、文章で続けるかを聞いて待つこと、黙って切り替えないことを調べ、1つずつ消した写しで不合格になることを確かめる。
- `AC-16`: `python3 -m pytest -q tests/test_design_mockup_skill.py tests/test_skill_structure.py tests/test_vendored_skills.py tests/test_retro_skill.py` が通り、`wc -m skills/sdd-design/SKILL.md` が 16000 以下であることを確かめる。`git diff` で消えた規則がないことを1文ずつ確かめ、両方の結果を報告に残す。
- `AC-17`: `git diff --exit-code origin/main -- docs/superpowers/specs/2026-08-28-sdd-framework-design.md` が終了コード 0 で終わることを確かめる。差分があれば不合格。

## Task 3: Confirm the real browser and cloud displays

**Spec and dependencies:** 設計書の「テスト」と「Examples」。Task 1 のコマンドと Task 2 の手順を使う。クラウドの確認には、クラウドのセッションと、見え方を答える人が必要である。

**Deliverable:** `docs/evaluations/design-mockup-preview.md`。確かめた日、環境、手順、観察した結果を書く。人の名前、メールアドレス、セッションの URL は書かない。

`design-mockups.md` の手順どおりに、ログイン画面の A案（1列）と B案（左右2列）を並べた画面案を作り、両方の確認で同じファイルを使う。画面案とスクリーンショットは Git に入れない。Playwright は導入済みのものを Node から使い、`playwright install` を実行しない。この確認用のスクリプトは、scratchpad に置いてコミットしない。

クラウドの表示を人に見せたら、案が見えるか、見比べられるかを聞いて待つ。人が見えないと答えたら、原因を調べて Task 1 か Task 2 の成果物を直し、もう一度見せる。人の回答が得られるまで、この Task を完了にしない。スクリーンショットや自分の判断で、人の確認に代えない。

最後に `CLAUDE.md` のとおり、テストを4つに分けて全件実行し、4つすべての結果を確かめる。

### Verification

- `AC-04`: `start` が示した URL を Chromium で開き、枠の中に A案と B案の文字が見えることを確かめ、スクリーンショットを目で見る。空白、エラー、案の欠けがあれば不合格。URL の形、観察した文字、結果を記録に残す。
- `AC-05`: クラウドのセッションで同じファイルをアプリ内に表示し、人から、2つの案が見えて見比べられたという回答を得る。回答がないか、見えないという回答なら不合格。使った表示機能、ファイルの SHA-256、人の回答の要旨を記録に残す。
- `AC-07`: Chromium でページを開いたまま、直した画面案を保存する。ページの操作も再読み込みもせずに、5秒以内に枠の中が新しい内容に変わり、URL が同じであることを確かめる。変わらなければ不合格。前後の文字とかかった時間を記録に残す。
- `AC-13`: Chromium で画面案を開いている間の要求をすべて集め、`http://127.0.0.1:<port>/` 以外への要求が0件であることを確かめる。1件でもあれば不合格。要求先の一覧を記録に残す。
