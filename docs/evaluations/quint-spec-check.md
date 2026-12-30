# 設計書の Quint の検査

設計書は `docs/sdd/specs/2026-12-30-quint-spec-check-design.md`、計画は `docs/sdd/plans/2026-12-30-quint-spec-check.md`。

## 本物の Quint での確認

2026-12-30 に、偽のコマンドを使わずに確かめた。

- 環境: Linux 6.18.44、Python 3.13.18、Node.js 22.24.0、OpenJDK 21.0.13.1
- 版: Quint 0.35.1（`scripts/quint-spec install` で `~/.sdd/quint/0.35.1` に導入。約 232 MB）
- 場所: 使い捨ての Git リポジトリ。コミットしていない

### 導入

この環境に約 260 MB を入れてよいかを人に聞き、「入れてよい」と承諾を得てから導入した。

1回目の導入（14秒、終了コード 0）では、導入前の `node` と `java` の版を記録していなかった。そのため、同じ承諾の範囲で、入れたものを消して同じ場所に入れ直し、前後を比べた。使い捨てのリポジトリと pack のリポジトリの `git status --porcelain`（どちらも空）、`node --version`、`java -version` の出力は、導入の前後で同じだった。

### 使った設計書

穴のある版は次のとおり。

````markdown
# HTML を古いままコミットしない

**Quint:** required

文章を1回編集すると、文章の版が1つ進む。HTML を作り直すと、HTML は今の文章の版になる。
編集と作り直しは、どちらもいつでもできる。

```quint
module page {
  var text: int
  var html: int
  var committedStale: bool
  action init = all { text' = 1, html' = 1, committedStale' = false }
  action edit = all { text < 4, text' = text + 1, html' = html, committedStale' = committedStale }
  action author = all { html' = text, text' = text, committedStale' = committedStale }
  action commit = all { html > 0, committedStale' = (html != text), text' = text, html' = html }
  action step = any { edit, author, commit }
```

コミットするときは、HTML があることを確かめる。

- `AC-01`: HTML が文章より古い間は、コミットできない。

```quint
  invariant neverCommitStale = not(committedStale)
  observation editedAfterPage = text > html
}
```
````

ほかの版は、次だけが違う。

| 版 | 違い |
|---|---|
| 直した版 | 文を「コミットするときは、HTML の版が文章の版と同じことを確かめる。」に、`commit` の条件を `html == text` にした |
| 起きない `observation` がある版 | 直した版に `observation editedFiveTimes = text > 5` を足した。編集は `text` が 4 になるまでなので起きない |
| 型の誤りがある版 | 直した版の `author` を `html' = true` にした |

### 結果

コマンドは `python3 -B <pack-root>/scripts/quint-spec check <版>.md`。

| 版と条件 | `result` | 終了コード | 時間 |
|---|---|---|---|
| 穴のある版 | `failed` | 1 | 4.9 秒 |
| 直した版 | `passed-full` | 0 | 6.8 秒 |
| 起きない `observation` がある版 | `failed` | 1 | 10.8 秒 |
| 型の誤りがある版 | `error` | 2 | 0.4 秒 |
| 直した版、Java なし | `passed-simple` | 0 | 3.0 秒 |
| 穴のある版、Java なし | `failed` | 1 | 1.0 秒 |
| 直した版、空の `HOME` | `not-checked` | 3 | 0.1 秒 |

- Java なしは、`JAVA_HOME` を外し、`PATH` を `node` と `python3` だけのディレクトリにした。
- 空の `HOME` には、検査のあとも何も作られなかった。
- どの検査の出力にも `Fetching` はなく、標準エラー出力は空だった。導入先のファイルの一覧（5,125件）は、4つの版の検査の前後で同じだった。
- 検査のあとに、検査の道具のプロセスは残っていなかった。

穴のある版。文章が 2 に進み、HTML が 1 のままコミットされる。

```json
{
 "result": "failed",
 "version": "0.35.1",
 "check": "full",
 "limits": {
  "full_steps": 10,
  "simple_steps": 20,
  "samples": 10000
 },
 "full_check_skipped": null,
 "violated": [
  "neverCommitStale"
 ],
 "trace": [
  {
   "committedStale": false,
   "html": 1,
   "text": 1
  },
  {
   "committedStale": false,
   "html": 1,
   "text": 2
  },
  {
   "committedStale": true,
   "html": 1,
   "text": 2
  }
 ],
 "unreached": [],
 "reason": null
}
```

直した版。

```json
{
 "result": "passed-full",
 "version": "0.35.1",
 "check": "full",
 "limits": {
  "full_steps": 10,
  "simple_steps": 20,
  "samples": 10000
 },
 "full_check_skipped": null,
 "violated": [],
 "trace": [],
 "unreached": [],
 "reason": null
}
```

起きない `observation` がある版。

```json
{
 "result": "failed",
 "version": "0.35.1",
 "check": "full",
 "limits": {
  "full_steps": 10,
  "simple_steps": 20,
  "samples": 10000
 },
 "full_check_skipped": null,
 "violated": [],
 "trace": [],
 "unreached": [
  "editedFiveTimes"
 ],
 "reason": "never happens within 10 steps"
}
```

型の誤りがある版。

```json
{
 "result": "error",
 "version": "0.35.1",
 "check": null,
 "limits": {
  "full_steps": 10,
  "simple_steps": 20,
  "samples": 10000
 },
 "full_check_skipped": null,
 "violated": [],
 "trace": [],
 "unreached": [],
 "reason": "typecheck failed (exit 1): Error [QNT000]: Couldn't unify int and bool\nTrying to unify int and bool\nTrying to unify (_t16, _t16) => bool and (int, bool) => _t17\n\n\n  at spec line 15:25\n  7:   action author = all { html' = true, text' = text, committedStale' = committedStale }\n                             ^^^^^^^^^^^^\n\nerror: typechecking failed"
}
```

直した版、Java なし。

```json
{
 "result": "passed-simple",
 "version": "0.35.1",
 "check": "simple",
 "limits": {
  "full_steps": 10,
  "simple_steps": 20,
  "samples": 10000
 },
 "full_check_skipped": "Java is not installed",
 "violated": [],
 "trace": [],
 "unreached": [],
 "reason": null
}
```

穴のある版、Java なし。簡易検査の手順はでたらめに選ぶので、関係のない手が混ざる。

```json
{
 "result": "failed",
 "version": "0.35.1",
 "check": "simple",
 "limits": {
  "full_steps": 10,
  "simple_steps": 20,
  "samples": 10000
 },
 "full_check_skipped": "Java is not installed",
 "violated": [
  "neverCommitStale"
 ],
 "trace": [
  {
   "committedStale": false,
   "html": 1,
   "text": 1
  },
  {
   "committedStale": false,
   "html": 1,
   "text": 1
  },
  {
   "committedStale": false,
   "html": 1,
   "text": 1
  },
  {
   "committedStale": false,
   "html": 1,
   "text": 1
  },
  {
   "committedStale": false,
   "html": 1,
   "text": 2
  },
  {
   "committedStale": true,
   "html": 1,
   "text": 2
  }
 ],
 "unreached": [],
 "reason": null
}
```

直した版、空の `HOME`。

```json
{
 "result": "not-checked",
 "version": "0.35.1",
 "check": null,
 "limits": {
  "full_steps": 10,
  "simple_steps": 20,
  "samples": 10000
 },
 "full_check_skipped": null,
 "violated": [],
 "trace": [],
 "unreached": [],
 "reason": "Quint 0.35.1 is not installed"
}
```

### 穴が見つかったときに人に示す文

`skills/sdd-design/references/quint.md` の「When a rule breaks」に従って、穴のある版の結果から書いた。

> 決めた内容に穴が見つかりました。次の順で進むと、古い HTML がコミットされます。
>
> 1. 文章と HTML がそろっている。
> 2. 文章を編集する。HTML は前のまま残る。
> 3. コミットする。HTML はあるので確認を通り、古い HTML が入る。
>
> 直し方は2つあります。
>
> - **HTML が最新のときだけコミットできるようにする（おすすめ）**: 編集したあとは、HTML を作り直すまでコミットできません。古い HTML は入りません。
> - **古い HTML でもコミットを許す**: 編集してすぐコミットできますが、読む人が古い内容を見ることがあります。選ぶ場合は、許すことを文章と Quint の両方にルールとして書きます。
>
> どちらにしますか？

この文では承認を求めていない。

### 設計書に書いた記録

直した版。

````markdown
## Quint check

- Quint の版: 0.35.1
- 行った検査: 完全な検査（full）
- 上限: 完全な検査は 10 手まで、簡易検査は 20 手まで、でたらめな手順 10000 通り
- 結果: passed-full
````

直した版、Java なし。

````markdown
## Quint check

- Quint の版: 0.35.1
- 行った検査: 簡易検査だけ（simple only）
- 上限: 簡易検査は 20 手まで、でたらめな手順 10000 通り
- 結果: passed-simple
- 完全な検査はしていない。理由: Java is not installed（Java が入っていない）
````
