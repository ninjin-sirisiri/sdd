# HTML Embedded CSS Implementation Plan

**Goal:** HTML を1ファイルだけ開いても CSS が効くようにし、AI が書くのは本文だけにして、CSS や指紋などは sdd が機械的に付ける。

**Architecture:** 自動部分（CSS、CSP、指紋、注記）を扱う処理を `scripts/sddlib/html_finish.py` に集め、HTML worker、`html-docs finish`、`html-docs restyle`、検査が同じ処理を使う。検査とコミットの判断は `html_policy.py` に置き、hook はそれを呼ぶだけにする。最後に、作成済みの HTML を `restyle` で変換する。

**Tech Stack:** Python 3.11+ の標準ライブラリ、pytest、Git。再生だけに Quint `0.35.1` と `pytest-quint-connect` 1.12.0、表示の確認だけに Chromium を使う。

**Spec:** `docs/sdd/specs/2026-12-31-html-embedded-css-design.md`

## Global Constraints

- CSS は `docs/sdd/assets/sdd.css` の中身を使う。なければ pack の `assets/sdd.css` を置き、すでにあれば上書きしない。
- CSP の `style-src` には、埋め込んだ CSS の SHA-256 の照合値だけを書く。`'unsafe-inline'` は使わない。
- `style` 属性、2つ目の `<style>`、SVG の中の `<style>`、スクリプト、外部の読み込みは、今と同じく禁止する。
- CSS に、`@import`、`data:` 以外の `url()`、`</style` のいずれかがあれば埋め込まず、HTML を変えずに、該当箇所と理由を示す。
- 本文が今の Markdown の検査に落ちたら、指紋を付けず、HTML を変えない。
- 付け直しは、本文と指紋を変えない。AI を呼ばない。
- 埋め込んだ CSS が古いだけでは、検査に落とさず、コミットも止めない。
- Markdown が変わらない場合、HTML だけのコミットは、自動部分だけの変更に限って通す。
- 自動作成が有効なリポジトリでは、作業中の AI は HTML を書かない。
- 検証記録が付いた `semantic-v1` の HTML は、付け直しで変えない。
- 失敗した場合や、途中で Markdown か HTML が変わった場合は、元の HTML を残す。
- 承認済みの spec と plan の Markdown は書き換えない。
- 判断は `scripts/sddlib/` に置き、adapter に複製しない。`scripts/` は標準ライブラリだけで動く。
- リポジトリの自動テストは、ネットワークと AI を使わず、Quint も必要としない。
- すべての `skills/*/SKILL.md` は 16,000 文字以下にする。
- モデルを呼ぶ評価は行わない。

## File Structure

- `scripts/sddlib/html_finish.py`: 自動部分の作成、取り外し、比較、CSS の確認、仕上げ、付け直し（新規、Task 1〜3）
- `scripts/sddlib/html_policy.py`: 埋め込んだ CSS の検査（Task 1）、自動部分だけの変更の判断（Task 2）、指紋のない本文と、リンク方式の扱い（Task 3）
- `scripts/sddlib/html_authored.py`、`scripts/sddlib/html_worker.py`: 自動作成の HTML への埋め込みと報告（Task 1）
- `scripts/sddlib/html_docs.py`: `restyle`（Task 2）、`finish` と `prepare` の案内（Task 3）
- `adapters/claude/html_worker_hook.py`: コミット前の hook（Task 2）
- `adapters/claude/html_docs_hook.py`: 保存前と保存後の hook（Task 3）
- `tests/test_html_finish.py`: 上の自動テスト（新規、Task 1〜3）。今ある `tests/test_html_*.py` なども合わせる
- `tests/replay/`: Quint の写し、再生の driver、設定、版の指定（新規、Task 3）
- `docs/sdd/replays/html-embedded-css.md`: 再生の記録（新規、Task 3）
- `.gitignore`: `.artifacts/`（Task 3）
- `skills/`、`README.md`: 手順と説明（Task 4）
- `CONTEXT.html`、`docs/adr/*.html`、`docs/sdd/specs/*.html`、`docs/sdd/plans/*.html`: 変換（Task 4）
- `docs/evaluations/html-embedded-css.md`: 変換と表示の確認の結果（新規、Task 4）
- `.claude-plugin/plugin.json`: バージョンを `0.12.0` にする（Task 1）

skill の文章、`README.md` は英語、評価の文書と再生の記録は日本語で書く。

## Replay

設計書の Quint の決まりは、すべて本物のコードで再生する。

| 決まり | 再生 | 本物のコードで動かすもの |
|---|---|---|
| `currentDigestMeansCurrentBody`（`AC-05`） | する | 古い本文と新しい本文への `finish` |
| `restyleKeepsStale`（`AC-07`） | する | Markdown より古い HTML への `restyle` |
| `committedPageIsCurrent`（`AC-12`） | する | 検査を通したコミットと、古い HTML のコミットの拒否 |
| `textNeverCommittedAlone`（`AC-10`） | する | 本文だけが変わった HTML のコミットの拒否と、自動部分だけのコミット |
| `oldCssIsStillCurrentContent`（`AC-09`） | する | CSS が古い HTML のコミット |
| `mainNeverWritesInAuto`（`AC-13`） | する | 自動作成が有効なときの、作業中の AI による保存の拒否 |

- ライブラリ: `pytest-quint-connect` 1.12.0。開発のときだけの依存として、`tests/replay/requirements.txt` に版を固定して書く。この計画の承認は、この依存を足す同意を含む。
- 写し: `tests/replay/embedded_css.qnt`。driver: `tests/replay/replay_embedded_css.py`。普段の `python3 -m pytest` は、この名前のファイルを集めない。
- コマンド: リポジトリの一番上で `python3 scripts/quint-spec replay -- <venv>/bin/python -m pytest -q --quint-fresh tests/replay/replay_embedded_css.py`。`<venv>` は、リポジトリの外に作った仮想環境で、`tests/replay/requirements.txt` を入れたものとする。
- 範囲: 100通り、最大20手、seed 1。

2026-12-31 に、この環境で同じ版のライブラリが動き、この設計書の Quint のすべての操作名が driver に届くことを確かめた。

## Task 1: Embed the shared CSS in HTML that sdd creates

**Spec and dependencies:** 設計書の「HTML の形」「仕上げ」の「自動作成が有効なとき」「検査とコミット」の1つ目。前の Task への依存はない。

**Deliverable:** `scripts/sddlib/html_finish.py` の共通の処理、埋め込んだ CSS を持つ自動作成の HTML、その検査。担当する条件は `AC-01`、`AC-03`、`AC-11`、`AC-14`、`AC-16`。

**自動部分の形**

- head の中に、開始の注記、指紋の `meta`、CSP の `meta`、`<style>`、終了の注記を、この順で1つの塊として置く。CSP は `<style>` より前に置かないと効かない。文字コードと viewport は塊より前に置く。題と契約の `meta` は塊の外に置く。
- 注記は HTML のコメントにし、設計書の「HTML の形」が求める3つ（自動で挿入したこと、編集せず消さないこと、見た目の変え方）を、英語と日本語で短く書く。
- 照合値は、ブラウザが計算する値と一致させる。対象は、`<style>` と `</style>` の間の文字を UTF-8 にしたもので、先頭の改行も含む。HTML の読み込みでは CRLF が LF に変わるため、CSS の改行は LF にそろえてから埋め込み、計算する。書式は `'sha256-<base64>'`。
- CSS の確認では、コメントと CSS のエスケープで隠した `@import` と `url(` も見つける。`scripts/sddlib/design_mockup.py` の `_css_problems` に同じ種類の処理がある。
- HTML から自動部分を取り外す処理は、元の文字の位置で行い、本文のバイト列を変えない。`parse_html` で組み立て直さない。リンク方式の HTML では、指紋、CSP、CSS へのリンクを自動部分とみなす。今ある63件には、CSP の引用符が `&#x27;` のものと、末尾に `;` があるものが混ざっている。

**検査**

- `validate_html` は、埋め込んだ形とリンク方式のどちらか一方だけを通す。両方あるもの、どちらもないものは落とす。
- 埋め込んだ形では、`style-src` が、その `<style>` の照合値1つだけであることを確かめる。リンク方式では、今と同じ `'self'` を求める。
- `<style>` を認めるのは、head の中の1つだけにする。CSS に対する上の確認も行う。今の `_FORBIDDEN_TAGS` と `html_svg.py` の禁止は、ほかの場所では残す。
- 埋め込んだ CSS が今の `docs/sdd/assets/sdd.css` と違う場合と、リンク方式の場合は、警告に理由と `html-docs restyle` のコマンドを入れる。どちらも落とさない。ファイルがない場合は、CSS の違いを警告しない。
- `semantic-v1` の検証記録が CSS の指紋を持つ規則は変えない。

**自動作成**

- `assemble_page` は CSS を受け取り、埋め込んだページを返す。CSS は `html_worker.py` が読む。CSS を埋め込めない場合は、AI を呼ぶ前に失敗とし、古い HTML を残して理由を示す。
- 書く AI と確認する AI への入力に、CSS と注記を入れない。前の HTML を書く AI に渡す処理も確かめる。
- 完成の報告（`author` の結果）に、CSS、指紋、安全の設定を sdd が自動で付けたことを書く。

`.claude-plugin/plugin.json` の `version` を `0.12.0` にする。

### Verification

- `AC-01`: `python3 -m pytest -q tests/test_html_finish.py tests/test_html_assembly.py tests/test_html_worker.py` で、偽の `claude` を使って作った HTML を調べる。`docs/sdd/assets/sdd.css` の中身を持つ `<style>` が1つで、CSS へのリンクがなければ合格。独自の色に変えた CSS が入らず、pack の CSS が入れば不合格。さらに、その HTML だけを空のディレクトリに置いて Chromium で開き、`getComputedStyle(document.body).fontFamily` が CSS の値になることを確かめる。値を残す。
- `AC-03`: 偽の `claude` が受け取ったすべての入力を調べる。最初の作成、やり直し、作り直しの3つで、CSS に入れた目印の文字と注記がどの入力にもなく、保存された HTML にはあれば合格。1つでも入力にあれば不合格。
- `AC-11`: 正しい HTML から、照合値の1文字、`style` 属性、2つ目の `<style>`、body の中の `<style>`、SVG の中の `<style>`、`<script>`、外部の画像、`'unsafe-inline'`、リンクと `<style>` の併用を、それぞれ1つだけ加えたものを `validate_html` に渡す。すべて落ち、元の HTML が通れば合格。
- `AC-14`: 作成した HTML に開始と終了の注記が1つずつあり、3つの内容を含み、`author` の結果が自動で付けたことを述べていれば合格。どれかを消すとテストが落ちることを確かめる。
- `AC-16`: `@import`、外部の `url()`、相対パスの `url()`、エスケープした `url(`、`</style` のそれぞれを含む CSS で自動作成を動かす。偽の `claude` が呼ばれず、前の HTML のバイト列が同じで、該当箇所と理由が出れば合格。`data:` の `url()` は埋め込めれば合格。

## Task 2: Restyle existing HTML and commit style-only changes

**Spec and dependencies:** 設計書の「付け直し」「検査とコミット」「エラーと拒否」。Task 1 の `html_finish.py` を使う。

**Deliverable:** `python3 scripts/html-docs restyle {--all | <target>.md ...}`、自動部分だけのコミットの判断。担当する条件は `AC-07`、`AC-08`、`AC-09`、`AC-10`、`AC-15`、`AC-16`、`AC-18`。

**`restyle`**

- `--all` は、作業ツリーにある対象文書の HTML をすべて調べる。`html_docs.py` の `_worktree_companions` が使える。
- 自動部分だけを置き換える。指紋の値は、古くてもそのまま塊の中へ移す。題と本文を含む残りのバイト列は変えない。
- 自動作成の設定を見ない。AI を呼ばない。
- 指紋がない、2つある、形式が正しくない HTML、読めない HTML、検証記録（`Target.receipt_relative` のファイル）がある HTML は、変えずに名前と理由を示す。`semantic-v1` でも記録がなければ変える。
- 検証記録がある HTML は、失敗ではなく「対象外」として数える。ほかの変えられない HTML は失敗とし、終了コードを0以外にする。
- CSS を読めない、または埋め込めない場合は、1件も変えずに止める。
- 出力は、ほかのコマンドと同じ JSON にする。変えた HTML、変わらなかった HTML、対象外、失敗を分けて示し、CSS と安全の設定を自動で更新したことを `message` に書く。
- 保存は、同じディレクトリの一時ファイルから置き換える。置き換える直前に、HTML が読んだときと同じかを確かめる。`html_worker.py` の `_save` と同じ処理は、共有する。

**コミットの判断**

- `check_freshness` は、`companion` だけが変わった組で、変更前の HTML と比べられるようにする。変更前の内容は `html_docs.py` が渡す。`--staged` では `HEAD`、`--base` では merge-base の内容を使う。`_baseline_revision` が使える。
- 自動部分を除いた残りのバイト列と、指紋が同じなら通す。変更後の HTML は、`validate_html` にも通す。同じ場合は、`semantic-v1` でも検証記録の作り直しを求めない。ただし、検証記録がある HTML は今の規則のままにする。
- 変更前の HTML がない場合は、今と同じく拒否する。`--paths` の動作は変えない。
- `html_worker_hook.py` は、`html-docs check --staged` の結果に従う。`_missing` が、通してよい HTML を外すよう案内しないことを確かめる。

### Verification

- `AC-07`: リンク方式と、古い CSS を埋め込んだ HTML の両方に `restyle` を実行する。指紋の値と、自動部分を除いたバイト列が前後で同じで、CSS と CSP だけが新しく、偽の `claude` が呼ばれなければ合格。Markdown を変えた後の古い HTML は、付け直した後も `html-docs check` が指紋の不一致で落とせば合格。
- `AC-08`: 正常な2件の間に、検証記録がある HTML、指紋がない HTML、UTF-8 でない HTML を置いて `restyle --all` を実行する。正常な2件が変わり、残り3件のバイト列が同じで、名前と理由が出て、終了コードが0以外なら合格。検証記録がある HTML だけが残る場合の終了コードは0とする。
- `AC-09`: HTML を作った後に `docs/sdd/assets/sdd.css` の色を変える。`check --paths`、Markdown と HTML を変えたときの `check --staged`、`check --base` がすべて通り、`--paths` の警告に `restyle` のコマンドがあれば合格。
- `AC-10`: `restyle` だけをした HTML を、HTML だけでコミットする。`check --staged`、`check --base`、自動作成が有効なリポジトリの Claude Code のコミット前の hook がすべて通れば合格。同じ HTML の本文を1文字変えたもの、題を変えたもの、指紋を変えたものは、3つとも拒否すれば合格。
- `AC-15`: 自動部分の `<style>` を消したもの、CSS を書き換えたもの、注記の片方を消したものに `restyle` を2回実行する。1回目で正しい内容に戻り、2回目でバイト列が変わらなければ合格。指紋を消したものは、付け直さずに理由を示せば合格。
- `AC-16`: 埋め込めない CSS で `restyle --all` を実行し、すべての HTML のバイト列が同じで、該当箇所と理由が出れば合格。
- `AC-18`: 置き換えの直前に HTML を書き換えた場合と、置き換えが失敗した場合を、テスト用の差し込みで作る。その時点の HTML が残り、一時ファイルが残らず、失敗として示されれば合格。

## Task 3: Finish hand-written bodies and replay the rules

**Spec and dependencies:** 設計書の「仕上げ」の「自動作成が無効なとき」「検査とコミット」「順序と権限の規則」。Task 1 と Task 2 の処理を使う。再生は `skills/sdd/references/quint-replay.md` の手順に従う。

**Deliverable:** `python3 scripts/html-docs finish <target>.md`、指紋のない本文を受け取る hook、リンク方式の扱い、再生と記録。担当する条件は `AC-04`、`AC-05`、`AC-07`、`AC-09`、`AC-10`、`AC-12`、`AC-13`、`AC-14`、`AC-15`、`AC-17`、`AC-18`。

**`finish`**

- 自動作成の設定を先に読む。有効なら何も変えずに止まり、自動で作成されることを示す。設定を読めなければ、原因を示して止まる。
- `<main>` がない HTML は、書かれた内容を `<main>` の中身とみなし、head、スキップリンク、文書の種類を示す header、目次、`<main>` を sdd が作る。完全な HTML でも、body の中身だけでもよい。言語は `_language_from_source`、題は `_source_title`、枠は `assemble_page` の形を使い、同じ枠を2つ作らない。
- `<main>` がある HTML は、body を保ち、見出しの `id` と目次のリンクだけを直す。目次がなければ足す。
- 見出しの `id` は、`expected_headings` と同じ関数で決める。見出しの数、順番、文字が Markdown と違えば、`id` を付けずに検査の問題として示す。
- `authored-v1` と `semantic-v1` の HTML は、契約の `meta`、`id`、目次を保ち、head の自動部分だけを付ける。検証記録の規則は変えない。
- 組み立てた HTML を、今の Markdown の指紋を付けた形でメモリ上で `validate_html` に渡す。通った場合だけ保存する。落ちた場合は、ファイルを変えずに、すべての問題を示す。
- 保存の直前に、Markdown と HTML が読んだときと同じかを確かめる。
- 結果の `message` に、CSS、指紋、安全の設定、`id`、目次のうち自動で付けたものと、手で編集しないことを書く。

**hook と検査**

- `check_edit` と `html_docs_hook.py` は、指紋がない HTML を仕上げ前の本文として通す。保存後の hook も落とさず、`finish` のコマンドを示す。指紋が2つある HTML と、形式が正しくない HTML は、今と同じく拒否する。
- 指紋が最新の HTML だけの編集を拒む規則、Markdown と HTML を1回の操作で編集することを拒む規則、自動作成が有効なときに拒む規則は変えない。
- `html-docs check` は、指紋がない HTML を今と同じく落とす。その文に `finish` のコマンドを入れる。
- Markdown と HTML の両方が変わった `--staged` と `--base` の検査では、リンク方式を拒否し、変換のコマンドを示す。`--paths` では警告だけにする。自動作成が有効なら `restyle`、無効なら `finish` か `restyle` を示す。
- `prepare` は残し、指紋と `id` を書き写すよう求める案内を、`finish` を使う案内に変える。出力の項目は変えない。

**再生**

- 写しは `python3 scripts/quint-spec export docs/sdd/specs/2026-12-31-html-embedded-css-design.md tests/replay/embedded_css.qnt` で作り、手で直さない。
- driver は、手順ごとに新しい一時の Git リポジトリを使い、`html-docs` の処理、hook の `handle_payload` と `commit_denial`、`git commit` を本物のまま動かす。速くするため、`html-docs` と hook は同じプロセスで呼ぶ。自動作成は、今ある偽の `claude`（`tests/test_html_worker.py`）を使い、待ち時間だけを短くする。
- 状態 `s` のすべての項目を比べる。版の番号は、作業ツリーと `HEAD` の Markdown、CSS、HTML を読んで決める。Quint が示した値を写して返さない。`finishRefused` などの印は、本物の結果と、コミットの前後の `HEAD` の違いから決める。
- `saveBody` の古い本文は、その版の Markdown に合う本文にする。
- 次の操作では、許されないはずの操作も本物のコードに試させる。通ってしまえば状態が変わり、違いとして見つかる。どれも、その操作の後は必ず拒否されるはずのものである。
  - `editMarkdown` の後: Markdown と古い HTML を一緒にコミットする。
  - `saveBody` の後: 指紋がない HTML をコミットする。
  - `workerSave` の前: 作業中の AI として HTML を `Write` する。後: HTML だけをコミットする。
  - `rest`: 何も実行しない。
- 知らない操作名は失敗にする。
- 再生が合格し、コミットした後に、6つの決まりを1つずつ破る。壊す場所の例は、`finish` の検査を飛ばす、`restyle` が今の指紋を書く、`check_freshness` が指紋の違いを見逃す、HTML だけの変更をすべて通す、古い CSS を検査で落とす、自動作成が有効なときの拒否を外す。それぞれ、状態の違いで落ちることを確かめ、元に戻して `git diff` が空であることを確かめる。最後にもう一度、正しいコードで再生する。
- `docs/sdd/replays/html-embedded-css.md` に、`quint-replay.md` の形で記録する。

### Verification

- `AC-04`: 自動作成が無効な一時のリポジトリで、spec、plan、ADR、`CONTEXT.md` のそれぞれについて、body の中身だけを hook を通して保存し、`finish` を実行する。CSS、指紋、CSP、文字コード、viewport、`id`、目次がそろい、`html-docs check --paths` が通れば合格。日本語、記号、同じ見出しのくり返しを含める。
- `AC-05`: Markdown の段落と見出しを変え、本文を古いままにして `finish` を実行する。HTML のバイト列が同じで、指紋が付かず、2つの問題が両方出れば合格。再生でも、`finish` の検査を飛ばした変更を状態の違いで見つければ合格。
- `AC-07`: 再生で、`restyle` が今の指紋を書く変更を、状態の違いで見つければ合格。正しいコードでは合格すること。
- `AC-09`: 再生で、古い CSS を検査で落とす変更を、状態の違いで見つければ合格。正しいコードでは合格すること。
- `AC-10`: 再生で、HTML だけの変更をすべて通す変更を、状態の違いで見つければ合格。正しいコードでは合格すること。
- `AC-12`: 指紋がない本文の `Write` と、続けての `Edit` が hook を通り、`check --staged` では拒否されれば合格。指紋が2つある HTML と、形式が正しくない HTML の保存は拒否されること。指紋が古い HTML の `check --staged` が拒否されること。再生でも、指紋の違いを見逃す変更を状態の違いで見つければ合格。
- `AC-13`: 自動作成が有効なリポジトリで、`Write`、`Edit`、`MultiEdit` が拒否され、`finish` が HTML のバイト列を変えずに理由を示せば合格。再生でも、拒否を外した変更を状態の違いで見つければ合格。
- `AC-14`: `finish` と `restyle` の結果、保存後の hook の文が、sdd が自動で付けることと、手で編集しないことを述べていれば合格。それぞれの文を消すとテストが落ちることを確かめる。
- `AC-15`: 仕上げた HTML から、`<style>`、注記、指紋、CSP をそれぞれ消したものに `finish` を2回実行する。1回目で元のバイト列に戻り、2回目で変わらなければ合格。
- `AC-17`: リンク方式の HTML が、`--paths` では警告付きで通り、Markdown と一緒に変えた `--staged` と `--base` では拒否され、変換のコマンドが出れば合格。Markdown を変えていないほかの文書がリンク方式でも、その2つの検査が通れば合格。
- `AC-18`: `finish` の保存の直前に Markdown を変えた場合、HTML を変えた場合、置き換えが失敗した場合に、その時点の HTML が残り、理由が出れば合格。

## Task 4: Convert the documents and explain the automatic part

**Spec and dependencies:** 設計書の「AI の混乱を防ぐ対策」「置き換える範囲」「確かめ方」。Task 1〜3 のコマンドを使う。

**Deliverable:** 変換した HTML、skill と `README.md` の説明、`docs/evaluations/html-embedded-css.md`。担当する条件は `AC-01`、`AC-02`、`AC-06`、`AC-14`、`AC-19`。

**説明**

- `skills/sdd-design/references/target-companions.md` の自動作成が無効なときの手順を、Markdown の保存、本文だけの HTML の保存、`finish`、`check` の順にする。AI が書くのは本文だけで、CSS などが増えるのは正常な動作だと書く。自動部分を読み込んで直そうとしないことも書く。
- `skills/sdd-design/SKILL.md`、`skills/sdd-plan/SKILL.md`、`skills/sdd/SKILL.md` の HTML の手順を合わせる。`skills/sdd-design/SKILL.md` は今 15,998 文字なので、足す分だけ、同じ節の言葉を短くする。
- `README.md` に、`finish`、`restyle`、CSS を変えたときの反映、古い HTML の変換、HTML だけのコミットの例外を書く。「Older stylesheets」「Limits」「Authoring Workflow」「Pre-save check」の、今と合わなくなる文を直す。
- 今ある文を調べるテスト（`tests/test_skill_structure.py` など）は、新しい手順を確かめる形に変える。確かめることを減らさない。

**変換**

- 変換の前に、対象文書の HTML の一覧と、それぞれの指紋、自動部分を除いたバイト列の SHA-256 を記録する。`python3 scripts/html-docs restyle --all` を実行し、同じ値を比べる。
- 対象は、既存の63件と、設計書やこの計画のように、その後リンク方式で作られた HTML である。Markdown は1バイトも変えない。
- 変換だけを、1つの独立したコミットにする。
- この checkout で動いている hook は、導入済みの pack の `0.11.0` で、HTML だけのコミットを拒否する。拒否されたら、別の方法で通さずに止まり、人に選んでもらう。選べるのは、pack をこの変更の版に更新して続ける、そのコミットの間だけ自動作成を無効にする、人が自分でコミットする、のいずれかである。無効にした場合は、直後に有効に戻す。

**表示の確認**

- 変換した HTML のうち、strict、`authored-v1`、`semantic-v1` を1件ずつ、空のディレクトリに置いて Chromium で開く。明るい配色と暗い配色で画像を撮り、崩れがないかを見る。
- 人に1件の HTML を渡し、Claude Desktop で開いて CSS の付いた表示になるかを確かめてもらう。答えを待ち、答えの言葉と日付を記録する。答えがない場合は未完了とし、Chromium の結果で代えない。CSS が効かない場合は、止まって結果を示す。

### Verification

- `AC-01`: 上の3件の HTML を、CSS のファイルがない場所で Chromium で開く。`getComputedStyle(document.body).fontFamily` が CSS の値になれば合格。3件の値と画像の見た結果を `docs/evaluations/html-embedded-css.md` に残す。
- `AC-02`: 人が Claude Desktop で1件を開き、CSS の付いた表示になると答えた記録があれば合格。記録には、開いたファイル、答えの言葉、日付を含める。人の答えがなければ不合格。
- `AC-06`: 変換の前後の一覧を比べる。件数が同じで、63件を含むすべての HTML の指紋と、自動部分を除いた SHA-256 が一致し、リンク方式が0件になり、すべての組で `python3 scripts/html-docs check --paths` が通れば合格。件数と結果を `docs/evaluations/html-embedded-css.md` に残す。
- `AC-14`: `python3 -m pytest -q tests/test_skill_structure.py tests/test_vendored_skills.py tests/test_retro_skill.py` で、`target-companions.md`、`skills/sdd-plan/SKILL.md`、`README.md` のそれぞれに、AI が書くのは本文だけで、CSS などは sdd が自動で付けることが書かれ、すべての `SKILL.md` が 16,000 文字以下なら合格。どれか1つから文を消すとテストが落ちることを確かめる。
- `AC-19`: `git diff --name-only origin/main...HEAD -- docs/sdd/specs docs/sdd/plans docs/adr CONTEXT.md` に出る Markdown が、この設計書とこの計画だけなら合格。`CLAUDE.md` の4つに分ける方法で全テストを動かし、4つの終了コードがすべて0で、ネットワークと AI を使わなければ合格。`python3 scripts/plugin-version --base origin/main` と `python3 scripts/html-docs check --base origin/main` も通ること。結果の件数を残す。
