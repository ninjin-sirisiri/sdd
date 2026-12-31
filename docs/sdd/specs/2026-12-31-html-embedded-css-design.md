# HTML への CSS の埋め込みと機械による仕上げ

**Classification:** architectural

**Acceptance contract:** `sdd-ac-v1`

**Quint:** required

**Chosen approach:** AI は HTML の本文だけを書く。その後、sdd のプログラムが、リポジトリ内の `docs/sdd/assets/sdd.css` の中身、指紋、安全の設定、目次などを HTML に付ける。既存の HTML も、本文を変えずに同じ形へ変換する。

この設計書で使う言葉は次のとおり。

- **指紋**: Markdown の正確な内容から計算した SHA-256 の値。HTML の `sdd-source-digest` に書き、HTML がどの Markdown に対応するかを示す。
- **自動部分**: HTML のうち、sdd が付けて管理する部分。CSS、指紋、安全の設定などを含む。
- **仕上げ**: AI が書いた本文を検査し、自動部分を付けること。
- **付け直し**: 本文と指紋を変えずに、CSS と安全の設定だけを今の内容にすること。

## 背景

- Claude Desktop で HTML を開くと、ほかのファイルが読み込まれない。今の HTML は CSS をリンクで読み込むため、CSS のない表示になる。
- 今の検査は、HTML 内の `<style>` を禁止し、共通の CSS へのリンクを1つ求める。
- HTML の自動作成が有効なリポジトリでは、指紋、目次、安全の設定をすでにプログラムが付けている。無効なリポジトリでは、作業中の AI が指紋と見出しの `id` を書き写している。
- このリポジトリには、CSS をリンクで読み込む HTML が63件ある。すべて `html-docs check` に通る。検証記録（`semantic-v1` の receipt）が付いた HTML はない。
- 2026-12-31 に、既存の設計書1件の CSS を `<style>` に置き換え、CSP（ブラウザに読み込みの制限を伝える設定）に CSS の照合値を書いて、Chromium で単独のファイルとして開いた。CSS は効いた。CSS を1か所書き換えると、照合値が合わず、CSS は効かなかった。Claude Desktop では試していない。
- この checkout では設計履歴の自動記録が有効でない。面談の回答は、会話をもとに照合した。

## 目的と対象外

- 目的: HTML のファイルを1つだけ開いても、CSS の付いた表示になる。
- 目的: AI は本文だけを書く。CSS、指紋などの必要な情報は、sdd が機械的に付ける。自動作成が無効なリポジトリでも同じにする。
- 目的: 既存の63件を、本文と指紋を変えずに変換する。
- 目的: CSS を変えた後、1回のコマンドで作成済みの HTML に反映できる。
- 目的: CSS が自動で入っていることに、後で HTML を読む AI が混乱しない。
- 対象外: 本文の作り直し、デザインの変更、Markdown への CSS の追加。
- 対象外: 承認済みの spec と plan の Markdown の書き換え。

## 置き換える範囲

次の文書の規則のうち、「Changed rules」の「変わる規則」に挙げたものを置き換える。文書の Markdown は書き換えない。HTML は、CSS の付け直しだけを行う。

- [Agent-authored HTML の設計](2026-09-01-agent-authored-html-design.md)
- [HTML の保存前の検査の設計](2026-12-23-html-save-check-design.md)
- [HTML の自動作成の設計](2026-12-24-html-auto-authoring-design.md)と、[その待ち方の設計](2026-12-24-html-auto-authoring-wait-design.md)

[ADR 0003](../../adr/0003-html-edit-order-and-freshness-gate.md) の、Markdown を先に編集し、古い HTML をコミットしない方針は変えない。HTML だけの変更を拒む規則には、自動部分だけの変更という例外を足す。

## HTML の形

- HTML の head は sdd が作る。文字コード、viewport、CSP、指紋、題、CSS を入れた `<style>` を1つ含む。CSS へのリンクは入れない。
- CSS は `docs/sdd/assets/sdd.css` の中身を使う。このファイルがなければ、今と同じく pack の `assets/sdd.css` を置いてから使う。すでにあれば上書きしない。
- CSP の `style-src` には、埋め込んだ CSS の SHA-256 の照合値だけを書く。`'unsafe-inline'` は使わない。
- `style` 属性、2つ目の `<style>`、SVG の中の `<style>`、スクリプト、外部の読み込みは、今と同じく禁止する。
- 自動部分の前後に、画面に出ない注記を置く。注記には、sdd が自動で挿入したこと、手で編集せず消さないこと、見た目を変えるときは `docs/sdd/assets/sdd.css` を編集して `html-docs restyle` を実行することを書く。
- CSS に、`@import`、`data:` 以外の `url()`、`</style` のいずれかがあれば埋め込まない。HTML を変えずに、該当箇所と理由を示す。

## 仕上げ

### 自動作成が有効なとき

HTML worker が、本文を組み立てるときに自動部分も付ける。書く AI と確認する AI には CSS を渡さない。検査と確認に通った HTML だけを保存する。

### 自動作成が無効なとき

1. AI が Markdown を保存する。
2. AI が、別の操作で HTML を保存する。書くのは `<body>` の中身だけでよい。CSS、指紋、CSP、見出しの `id`、目次は書かない。
3. AI が `python3 <pack-root>/scripts/html-docs finish <target>.md` を実行する。
4. コマンドが、本文を今の Markdown と照らして検査する。通れば自動部分を付け、HTML を一度に置き換える。
5. コマンドが、CSS、指紋、安全の設定などを自動で追加したことと、手で編集しないことを AI に伝える。

- 検査に落ちたら、HTML を変えず、指紋も付けない。見つかった問題をすべて示す。
- 見出しの `id` と目次は、既定の形（strict）の HTML に付ける。`authored-v1` と `semantic-v1` の HTML は、その契約の検査を使い、今ある `id` と目次を保つ。
- すでに仕上がった HTML に実行すると、自動部分を正しい内容に戻す。CSS や注記は増えない。
- 本文が Markdown と合うかは、今ある検査で判断する。今の検査で見つからない違いは、仕上げでも見つからない。
- 自動作成が有効なリポジトリでは、このコマンドは何も変えずに止まり、自動で作成されることを示す。

保存前の検査は、指紋のない HTML を仕上げ前の本文として通す。指紋が2つある HTML や、形式が正しくない HTML は、今と同じく拒否する。

## 付け直し

- `python3 <pack-root>/scripts/html-docs restyle --all` は、リポジトリ内のすべての対象文書の HTML を付け直す。Markdown のパスを並べると、その文書だけを付け直す。
- リンク方式の HTML は、埋め込む形に変える。
- 本文と指紋は変えない。Markdown より古い HTML は、付け直しても古いままになる。
- AI は呼ばない。自動作成が有効か無効かにかかわらず使える。
- 指紋のない HTML と、読めない HTML は変えずに名前と理由を示す。
- 検証記録が付いた `semantic-v1` の HTML は変えずに名前を示す。
- 1件が失敗しても、ほかの HTML の付け直しは続ける。最後に、変えた件数、変わらなかった件数、失敗した文書を示す。失敗があれば、終了コードを0以外にする。

## 検査とコミット

- `html-docs check` は、埋め込んだ CSS と CSP の照合値が一致することを確かめる。
- 埋め込んだ CSS が今の `docs/sdd/assets/sdd.css` と違っても、検査に落とさない。違いがあることと `restyle` のコマンドを知らせる。
- リンク方式の HTML は、Markdown を変えていなければ検査に通す。Markdown を変えた変更では、埋め込んだ形を求める。`check --paths` はどちらも通し、リンク方式なら変換のコマンドを知らせる。
- Markdown が変わらず、HTML の変更が自動部分だけなら、HTML だけでコミットできる。比べる前後の HTML から自動部分とリンクを除き、残りが同じで、指紋も同じ場合に限る。検証記録の作り直しは求めない。
- この判断は `scripts/sddlib/html_policy.py` に置き、pre-commit、PR の検査、Claude Code のコミット前の hook で同じものを使う。

## 順序と権限の規則

次の Quint は、Markdown の編集、本文の保存、仕上げ、付け直し、コミットの順序を表す。版は番号で表し、`-1` は指紋がないことを示す。`body` は本文がどの版の Markdown の内容かを、`text` は本文の文面の版を示す。

```quint
module embedded_css {
  type State = {
    auto: bool,
    md: int, css: int,
    body: int, text: int, digest: int, style: int,
    cMd: int, cBody: int, cText: int, cDigest: int, cStyle: int,
    mainWrote: bool, finishRefused: bool, restyledStale: bool,
    textCommittedAlone: bool, styleCommittedAlone: bool, oldCssCommitted: bool
  }

  var s: State

  action init = {
    nondet a = Set(true, false).oneOf()
    s' = {
      auto: a,
      md: 0, css: 0,
      body: 0, text: 0, digest: 0, style: 0,
      cMd: 0, cBody: 0, cText: 0, cDigest: 0, cStyle: 0,
      mainWrote: false, finishRefused: false, restyledStale: false,
      textCommittedAlone: false, styleCommittedAlone: false, oldCssCommitted: false
    }
  }

  action editMarkdown = all { s.md < 2, s' = { ...s, md: s.md + 1 } }

  action editCss = all { s.css < 2, s' = { ...s, css: s.css + 1 } }

  // 自動作成が無効なとき、AI が本文を保存する。古い内容のこともある。
  action saveBody = all {
    not(s.auto),
    s.digest != s.md,
    s.text < 3,
    nondet b = 0.to(s.md).oneOf()
    s' = { ...s, body: b, text: s.text + 1, digest: -1, mainWrote: true }
  }

  action finish = all {
    not(s.auto),
    s.body == s.md,
    s' = { ...s, digest: s.md, style: s.css }
  }

  action refuseFinish = all {
    not(s.auto),
    s.body != s.md,
    s' = { ...s, finishRefused: true }
  }

  // 自動作成が有効なとき、HTML worker が作る。人が頼んだ作り直しも含む。
  action workerSave = all {
    s.auto,
    s.text < 3,
    s' = { ...s, body: s.md, text: s.text + 1, digest: s.md, style: s.css }
  }

  action restyle = all {
    s.digest != -1,
    s.style != s.css,
    s' = { ...s, style: s.css, restyledStale: s.restyledStale or s.digest != s.md }
  }

  action record = s' = {
    ...s,
    cMd: s.md, cBody: s.body, cText: s.text, cDigest: s.digest, cStyle: s.style,
    textCommittedAlone: s.textCommittedAlone or (s.md == s.cMd and s.text != s.cText),
    styleCommittedAlone: s.styleCommittedAlone or (s.md == s.cMd and s.style != s.cStyle),
    oldCssCommitted: s.oldCssCommitted or s.style != s.css
  }

  action commitPair = all { s.md != s.cMd, s.digest == s.md, record }

  action commitStyleOnly = all {
    s.md == s.cMd,
    s.digest == s.cDigest,
    s.text == s.cText,
    s.style != s.cStyle,
    record
  }

  action rest = s' = s

  action step = any {
    editMarkdown, editCss, saveBody, finish, refuseFinish,
    workerSave, restyle, commitPair, commitStyleOnly, rest
  }
```

`AC-05` の規則: 今の Markdown の指紋を持つ HTML は、本文も今の Markdown の内容である。古い本文の仕上げは断り、指紋を付けない。

```quint
  invariant currentDigestMeansCurrentBody = s.digest == s.md implies s.body == s.md
  observation oldBodyWasRefused = s.finishRefused
```

`AC-07` の規則: 付け直しは、古い HTML を最新の扱いにしない。

```quint
  invariant restyleKeepsStale = s.digest == s.md implies s.body == s.md
  observation stalePageWasRestyled = s.restyledStale and s.digest != s.md
```

`AC-12` の規則: コミットされた HTML は、一緒にコミットされている Markdown の内容と指紋を持つ。

```quint
  invariant committedPageIsCurrent = s.cBody == s.cMd and s.cDigest == s.cMd
  observation stalePageWaits = s.digest != s.md and s.cMd > 0
```

`AC-10` の規則: Markdown が変わらないとき、本文が変わった HTML だけのコミットはできない。自動部分だけの変更はコミットできる。

```quint
  invariant textNeverCommittedAlone = not(s.textCommittedAlone)
  observation textChangedAlone = s.md == s.cMd and s.digest == s.md and s.text != s.cText
  observation styleCommitted = s.styleCommittedAlone
```

`AC-09` の規則: CSS が古い HTML も、内容が最新ならコミットできる。

```quint
  invariant oldCssIsStillCurrentContent = s.oldCssCommitted implies s.cBody == s.cMd
  observation committedWithOldCss = s.oldCssCommitted
```

`AC-13` の規則: 自動作成が有効なリポジトリでは、作業中の AI は HTML の本文を書かない。

```quint
  invariant mainNeverWritesInAuto = not(s.auto and s.mainWrote)
  observation workerWrote = s.auto and s.text > 0
}
```

## AI の混乱を防ぐ対策

- HTML の中に、「HTML の形」で決めた注記を置く。
- `finish` と `restyle` の報告、HTML worker の完成の報告に、sdd が自動部分を追加または更新したことを書く。
- `skills/sdd-design/references/target-companions.md`、`skills/sdd-plan/SKILL.md`、`README.md` に、AI が書くのは本文だけで、CSS などが増えるのは正常な動作だと書く。
- AI が自動部分を変えたり消したりしても、`finish` か `restyle` で元に戻せるようにする。

## 構成

- `scripts/sddlib/html_finish.py`（新規）: 自動部分の作成、取り外し、比較、CSS の確認。HTML worker、`finish`、`restyle`、検査が共有する。
- `scripts/sddlib/html_docs.py`: `finish` と `restyle` のコマンド。`prepare` は残し、指紋と `id` を書き写す案内をやめる。
- `scripts/sddlib/html_authored.py`、`html_worker.py`: 共有の処理で自動部分を付ける。
- `scripts/sddlib/html_policy.py`: 埋め込んだ CSS の検査と、自動部分だけの変更の判断。
- `adapters/claude/html_docs_hook.py`、`html_worker_hook.py`: 仕上げ前の本文の保存と、自動部分だけのコミットを通す。判断は共通の処理を呼ぶ。
- `skills/`、`README.md`、`tests/`、既存の HTML 63件。

## エラーと拒否

- 仕上げと付け直しは、一時ファイルに書いてから置き換える。失敗した場合や、途中で Markdown か HTML が変わった場合は、元の HTML を残す。
- `docs/sdd/assets/sdd.css` を読めない場合や、埋め込めない場合は、HTML を変えずに理由を示す。Markdown の編集は止めない。

## 確かめ方

- 自動テストで、各コマンド、検査、hook、コミットの成功と失敗を確かめる。モデルは呼ばない。
- 既存の63件は、変換の前後で本文と指紋が同じことを機械で比べる。
- 変換した HTML を、CSS のファイルがない場所で Chromium で開き、CSS が効くことを確かめる。
- 人が Claude Desktop で1件を開き、CSS の付いた表示になることを確かめる。ここからは試せないため、Chromium の結果で代えない。
- モデルを呼ぶ評価は、人が上限額を示して頼んだときだけ行う。この設計書の承認は、その依頼にならない。

## Quint check

- Quint の版: 0.35.1
- 行った検査: 全体の検査（full）
- 範囲: 10手までのすべての順序
- 結果: 合格（`passed-full`）。規則を破る順序はなく、確かめたい状況はすべて起きた。

## Changed rules

### 変わる規則

- HTML だけの変更はコミットできない → 自動部分だけの変更ならコミットできる。
- HTML 内の CSS は禁止で、共通の CSS へのリンクが必須 → sdd が埋め込んだ CSS だけを認める。
- AI が指紋を書く → 仕上げのコマンドが、本文の検査に通ったときだけ付ける。
- 指紋のない HTML は保存できない → 仕上げ前の本文として保存できる。ただし、コミットはできない。

### 変わらない規則

- Markdown を先に編集し、HTML とは別の操作で保存する。
- 内容が古い HTML はコミットできない。
- 自動作成が有効なら、作業中の AI は HTML を書かない。
- 失敗したときは、元の HTML を残す。
- スクリプトや外部サイトの読み込みは禁止する。

### なくす規則

- ない。

## Examples

- 自動作成が有効なとき、設計書の Markdown を保存すると、CSS 入りの HTML ができる。その1ファイルだけを Claude Desktop で開いても、見た目が整っている。
- 自動作成が無効なとき、AI が本文だけの HTML を保存し、仕上げのコマンドを実行する。CSS や指紋が付き、AI には何が追加されたかが伝わる。
- AI が Markdown だけを直し、古い本文のまま仕上げようとする。本文が合わないので指紋は付かず、直す箇所が示される。
- 見出しの色を変えて一括更新する。全件の色が変わり、本文は変わらない。
- AI が自動で入った CSS を誤って消す。コマンドをもう一度実行すると元に戻る。

## Agent decisions

- CSP に CSS の照合値を書き、埋め込んだ CSS だけを許可する。理由: 別の CSS が紛れ込んでも効かないようにするため。
- 外部を読み込む CSS は埋め込まず、理由を示して止める。理由: 単独で開くと表示が崩れるため。
- コマンドを、1件を仕上げる `html-docs finish` と、CSS を付け直す `html-docs restyle` に分ける。理由: 付け直しで、古い本文が最新の扱いになるのを防ぐため。
- Markdown を変えていないリンク方式の HTML は、検査に通す。理由: sdd を更新しただけで、ほかのリポジトリの作業が止まらないようにするため。
- 検証記録が付いた HTML は一括更新から外し、名前を示す。理由: 記録は HTML 全体と結び付いていて、変えると無効になるため。
- CSS は縮めずに埋め込む。1件あたり約12KB、63件で約0.8MB増える。理由: 差分を読みやすくするため。

## 未決事項

ない。

## Acceptance Criteria

- `AC-01`: 新しく作った HTML と仕上げた HTML は、`docs/sdd/assets/sdd.css` の中身を1つの `<style>` に持ち、CSS へのリンクを持たず、CSS のファイルがない場所で Chromium で開いても CSS が効く。
- `AC-02`: 人が Claude Desktop で HTML を1件開き、CSS の付いた表示になることを確かめた記録がある。
- `AC-03`: 自動作成が有効なリポジトリでは、HTML worker が自動部分を付け、書く AI と確認する AI への入力に CSS が含まれない。
- `AC-04`: 自動作成が無効なリポジトリでは、AI が `<body>` の中身だけを保存した後、`html-docs finish` が CSS、指紋、CSP、文字コードなどの基本設定、見出しの `id`、目次を付け、その HTML が検査に通る。
- `AC-05`: 本文が今の Markdown の検査に落ちる場合、`html-docs finish` は指紋を付けず、HTML を変えず、見つかった問題をすべて示す。
- `AC-06`: 既存の63件と、この設計書のように実装までにリンク方式で作られた HTML が、すべて埋め込む形に変わり、変換の前後で本文と指紋が同じで、すべて検査に通る。
- `AC-07`: `html-docs restyle` は、AI を呼ばずに CSS と CSP だけを更新し、本文と指紋を変えない。Markdown より古い HTML は、付け直した後も古いと判定される。
- `AC-08`: `html-docs restyle --all` は、検証記録が付いた HTML と変えられない HTML をそのまま残して名前を示し、ほかの HTML の付け直しを続ける。
- `AC-09`: 埋め込んだ CSS が今の `docs/sdd/assets/sdd.css` と違うだけでは、検査に落ちず、コミットも止まらない。
- `AC-10`: Markdown が変わらない場合、自動部分だけが変わった HTML はコミットでき、本文か指紋が変わった HTML だけのコミットは拒否される。
- `AC-11`: 埋め込んだ CSS と CSP の照合値が違う HTML、`style` 属性、2つ目の `<style>`、スクリプト、外部の読み込みを持つ HTML は、検査に落ちる。
- `AC-12`: 指紋がない HTML は仕上げ前の本文として保存できるが、指紋がない HTML と、内容が古い HTML はコミットできない。
- `AC-13`: 自動作成が有効なリポジトリでは、作業中の AI による HTML の `Write`、`Edit`、`MultiEdit` は今と同じく拒否され、`html-docs finish` は HTML を変えない。
- `AC-14`: 自動部分の前後に決めた注記があり、`finish`、`restyle`、HTML worker の報告と、skill の手順、`README.md` が、CSS などを sdd が自動で付けることを説明している。
- `AC-15`: 自動部分を変えたり消したりした HTML は、`finish` か `restyle` で正しい内容に戻り、くり返し実行しても CSS や注記が増えない。
- `AC-16`: `@import`、`data:` 以外の `url()`、`</style` のいずれかを含む CSS は埋め込まれず、HTML は変わらず、該当箇所と理由が示される。
- `AC-17`: リンク方式の HTML は、Markdown を変えていなければ検査に通り、Markdown を変えたコミットでは拒否されて、変換のコマンドが示される。
- `AC-18`: 仕上げと付け直しが失敗した場合や、途中で Markdown か HTML が変わった場合は、元の HTML が残る。
- `AC-19`: 承認済みの spec と plan の Markdown が変わらず、リポジトリの自動テストがモデルを呼ばずにすべて通る。
