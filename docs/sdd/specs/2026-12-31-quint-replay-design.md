# Quint の手順を実装で再生する（Spec 2）

**Classification:** architectural

**Acceptance contract:** `sdd-ac-v1`

**Quint:** required

**Chosen approach:** 設計書の Quint の写しと、本物のコードにつなぐテストをプロジェクトに残す。`quint-spec` コマンドに足す操作で、普段のテストとは別に動かす。実装の完了の前と、後から変更したときに再生し、動かせない場合やぶつかった場合は人に聞く。

[ロードマップ](2026-12-30-quint-specs-roadmap.md)の Spec 2 を扱う。Quint の書き方と検査は、[Spec 1 の設計書](2026-12-30-quint-spec-check-design.md)に従う。

この設計書で使う言葉は次のとおり。

- 「再生」は、Quint から出した操作の手順を本物のコードで実行し、1手ごとに、仕様とコードの状態を比べることを指す。
- 「接続用ライブラリ」は、再生を各言語のテストとして動かすためのライブラリを指す。
- 「つなぎのコード」は、Quint の操作ごとに本物のコードを呼び、その後の状態を読み取る、テスト用の短いコードを指す。
- 「写し」は、設計書から取り出し、プロジェクトに置いた Quint のファイルを指す。
- 「再生の記録」は、再生の動かし方と、確かめた決まりを書いた `docs/sdd/replays/` の文書を指す。

## 目的

- 実装と仕様のずれを、実装の完了の前に見つける。
- 後からの変更で生まれたずれも、同じ再生で見つける。

## やらないこと

- 実装が完全に正しいことの証明。確かめられるのは、試した手順の範囲だけである。
- Rust、JS/TS、Python 以外の言語のための、再生の部品の作成。
- 承認済みの設計書と計画の書き直し。
- 利用者のプロジェクトで、プッシュ後の自動テストに再生を加えること。
- AI を呼ぶ評価。AI がこの手順を守るかは、測らないままになる。

## 背景

2026-12-31 に、Quint `0.35.1` と3つの接続用ライブラリを、クラウド環境の一時的な場所で試した。定員2人とキャンセル待ちがある小さな予約機能を各言語で作り、100通り、最大15手の手順を再生した。

| 言語 | ライブラリと版 | 仕様どおりのコード | 定員を3人にしたコード | 待ち順を逆にしたコード |
|---|---|---|---|---|
| Rust | `quint-connect` 0.1.2 | 合格 | 不合格 | 不合格 |
| JS/TS | `@firfi/quint-connect` 4.1.0 | 合格 | 不合格 | 不合格 |
| Python | `pytest-quint-connect` 1.12.0 | 合格 | 不合格 | 不合格 |

- どの言語でも、ずれた操作と、仕様とコードの状態の違いが表示された。Rust では `QUINT_VERBOSE=2` が要る。
- Rust のライブラリは、Quint の実行方式を選べない。既定の方式の部品はこの環境で取得できなかったため、`--backend typescript` を足す中継用の `quint` を `PATH` の先頭に置いて動かした。
- Python のライブラリは、前に作った手順を使い回すことがある。`--quint-fresh` を付けると、毎回作り直す。
- JS/TS のライブラリは Node.js 22.19 以上が要る。

## 対象

- `**Quint:** required` の設計書を、Rust、JS/TS、Python で実装するときは、再生を必須にする。
- ロードマップは「接続用ライブラリがある言語（JS/TS、Python、Rust など）」としていた。この設計では、実際に試したこの3言語に限る。ほかの言語は、同じ方法で試して、ずれを見つけられることを確かめてから足す。
- ほかの言語では、決まりごとに普通のテストを書き、再生していないことを計画と再生の記録に書く。
- `**Quint:** none` の設計書では、新しい再生を作らない。

## 流れ

### 設計（`sdd-design`）

1. 再生の記録を読み、変えようとしている決まりが前の設計書にないかを調べる。
2. 前の決まりを変える場合は、「前の決まりを変えるとき」に従う。

### 計画（`sdd-plan`）

1. 実装する言語と、Node.js、Quint、言語の版、接続用ライブラリの条件を調べる。計画の段階で動かせないと分かったら、計画を保存する前に止めて人に聞く。
2. 計画に `## Replay` の節を書く。決まりごとに、再生するか、しないかを書く。再生しない決まりには、理由と、代わりの確かめ方を書く。
3. 接続用ライブラリの名前と版、写しとテストの置き場所、再生のコマンドも書く。計画の承認を、そのライブラリを開発用の依存として足してよいという承諾とする。
4. 写し、つなぎのコード、再生の実行を、その機能を作る Task に入れる。

### 実装（`sdd-execute`）

1. 写しを作り、つなぎのコードを書いて再生する。
2. ずれが見つかったら、コードを仕様に合わせて直し、再生し直す。仕様のほうが間違っていそうなら、止めて人に聞く。
3. 決まりごとに、コードをわざと1か所壊し、再生が状態の違いで不合格になることを確かめる。コンパイルの失敗や例外は、見つけたことに数えない。
4. 元に戻し、もう一度再生して合格することを確かめる。
5. 再生の記録を書く。

再生できない決まりが計画の承認の後に見つかったら、止めて人に聞く。

### 仕上げ（`sdd-finish` と小さな変更）

`docs/sdd/replays/` に記録されたすべての再生を動かし、最後のコードで合格したことを確かめてから、仕上げに進む。計画のない小さな変更でも、完了と伝える前に同じことをする。記録がないプロジェクトでは、何もしない。

## 順序の決まり

次の Quint は、1つの変更が完了するまでの順序を表す。`code` はコードが仕様に合っているか（`good`、`drifted`）と、わざと壊した状態（`broken`）を表す。`committed` は、最後にコミットしたコードの状態である。`oldRule` は前の決まりとの関係で、`kept` はぶつかっていない、`clash` はぶつかっている、`changed` は人が前の決まりを変えると決めたことを表す。設計書の承認で変えると決めた場合も `changed` とする。

```quint
module replay {
  var code: str
  var committed: str
  var replayed: str
  var sensed: bool
  var runnable: bool
  var asked: bool
  var excused: bool
  var oldRule: str
  var rewritten: bool
  var done: bool

  action init = {
    nondet c = Set("good", "drifted").oneOf()
    nondet r = Set(true, false).oneOf()
    nondet o = Set("kept", "changed").oneOf()
    all {
      code' = c, committed' = "none", replayed' = "none", sensed' = false,
      runnable' = r, asked' = false, excused' = false,
      oldRule' = o, rewritten' = false, done' = false,
    }
  }

  action runReplay = all {
    runnable, not(done), oldRule != "clash",
    replayed' = if (code == "good") "passed" else "failed",
    sensed' = (sensed or code == "broken"),
    code' = code, committed' = committed, runnable' = runnable, asked' = asked,
    excused' = excused, oldRule' = oldRule, rewritten' = rewritten, done' = done,
  }

  action fixCode = all {
    code == "drifted", replayed == "failed",
    code' = "good", replayed' = "none",
    committed' = committed, sensed' = sensed, runnable' = runnable, asked' = asked,
    excused' = excused, oldRule' = oldRule, rewritten' = rewritten, done' = done,
  }

  action breakCode = all {
    code == "good", replayed == "passed", not(sensed), not(done),
    code' = "broken", replayed' = "none",
    committed' = committed, sensed' = sensed, runnable' = runnable, asked' = asked,
    excused' = excused, oldRule' = oldRule, rewritten' = rewritten, done' = done,
  }

  action restoreCode = all {
    code == "broken", sensed,
    code' = "good", replayed' = "none",
    committed' = committed, sensed' = sensed, runnable' = runnable, asked' = asked,
    excused' = excused, oldRule' = oldRule, rewritten' = rewritten, done' = done,
  }

  action commitCode = all {
    code != "broken", not(done),
    committed' = code,
    code' = code, replayed' = replayed, sensed' = sensed, runnable' = runnable, asked' = asked,
    excused' = excused, oldRule' = oldRule, rewritten' = rewritten, done' = done,
  }

  action askHuman = all {
    not(runnable), not(asked), not(done),
    asked' = true,
    code' = code, committed' = committed, replayed' = replayed, sensed' = sensed,
    runnable' = runnable, excused' = excused, oldRule' = oldRule, rewritten' = rewritten, done' = done,
  }

  action humanAnswers = {
    nondet allowed = Set(true, false).oneOf()
    all {
      asked, not(runnable), not(excused),
      excused' = allowed, runnable' = not(allowed),
      code' = code, committed' = committed, replayed' = replayed, sensed' = sensed,
      asked' = asked, oldRule' = oldRule, rewritten' = rewritten, done' = done,
    }
  }

  action findClash = all {
    oldRule == "kept", not(done),
    oldRule' = "clash", replayed' = "none",
    code' = code, committed' = committed, sensed' = sensed, runnable' = runnable, asked' = asked,
    excused' = excused, rewritten' = rewritten, done' = done,
  }

  action humanSettlesClash = {
    nondet choice = Set("kept", "changed").oneOf()
    all {
      oldRule == "clash",
      oldRule' = choice,
      code' = code, committed' = committed, replayed' = replayed, sensed' = sensed,
      runnable' = runnable, asked' = asked, excused' = excused, rewritten' = rewritten, done' = done,
    }
  }

  action rewriteReplay = all {
    oldRule == "changed", not(rewritten), not(done),
    rewritten' = true, replayed' = "none", sensed' = false,
    code' = code, committed' = committed, runnable' = runnable, asked' = asked,
    excused' = excused, oldRule' = oldRule, done' = done,
  }

  action finish = all {
    not(done), code != "broken", committed == code, oldRule != "clash",
    oldRule == "changed" implies rewritten,
    or { all { replayed == "passed", sensed }, excused },
    done' = true,
    code' = code, committed' = committed, replayed' = replayed, sensed' = sensed,
    runnable' = runnable, asked' = asked, excused' = excused, oldRule' = oldRule, rewritten' = rewritten,
  }

  action changeLater = {
    nondet c = Set("good", "drifted").oneOf()
    nondet r = Set(true, false).oneOf()
    nondet o = Set("kept", "changed").oneOf()
    all {
      done,
      code' = c, committed' = committed, replayed' = "none", sensed' = sensed,
      runnable' = r, asked' = false, excused' = false,
      oldRule' = o, rewritten' = false, done' = false,
    }
  }

  action step = any {
    runReplay, fixCode, breakCode, restoreCode, commitCode, askHuman, humanAnswers,
    findClash, humanSettlesClash, rewriteReplay, finish, changeLater,
  }
```

`AC-04`: 再生を必須とする変更は、今のコードで再生に合格するまで、完了にしない。仕様とずれたコードのまま完了できるのは、再生を動かせず、人が今回だけの例外を認めた場合だけである。後から変更したコードには、前の合格も例外も使わない。再生しないことを計画で承認した決まりは、計画に書いた代わりの確かめ方で確かめる。

```quint
  invariant neverDoneWithDrift = (done and not(excused)) implies (code == "good" and committed == "good")
  observation driftIsFound = code == "drifted" and replayed == "failed"
  observation changedAfterDone = not(done) and committed != "none" and code != committed and replayed == "none"
```

`AC-05`: 決まりごとにコードを壊し、再生が不合格になることを確かめるまで、完了にしない。例外は、人が認めた場合だけである。再生を置き換えたら、新しい再生でも試す。再生を置き換えない後からの変更では、壊して試すことはやり直さず、再生に合格すればよい。

```quint
  invariant neverDoneUntested = done implies (sensed or excused)
  observation doneAfterBreaking = done and sensed
```

`AC-06`: わざと壊したコードは、コミットしない。元に戻して再生に合格するまで、完了にしない。

```quint
  invariant neverCommitBroken = committed != "broken" and not(done and code == "broken")
  observation brokenAndFound = code == "broken" and replayed == "failed"
```

`AC-07`: 再生を動かせないときに、人に聞かずに例外としない。

```quint
  invariant neverExcuseUnasked = excused implies asked
  observation humanAllowedIt = done and excused
```

`AC-08`: 前の決まりとぶつかったら、人が決めるまで、再生を書き換えず、完了にもしない。再生を書き換えるのは、人が前の決まりを変えると決めた場合だけで、その場合は置き換えるまで完了にしない。

```quint
  invariant neverHideClash = and {
    oldRule == "clash" implies not(done),
    rewritten implies oldRule == "changed",
    (done and oldRule == "changed") implies rewritten,
  }
  observation clashIsFound = oldRule == "clash"
  observation replacedAfterAnswer = done and rewritten
}
```

## `quint-spec` に足す操作

| 操作 | 動作 |
|---|---|
| `export <spec>.md <写し>.qnt` | 設計書の Quint を写しに書く。1行目に、元の設計書のパスを注釈で書く。この操作で作っていないファイルは上書きしない |
| `export --check <spec>.md <写し>.qnt` | 写しが設計書と同じかを調べる。何も書かない |
| `replay -- <コマンド>` | 固定した版の Quint を使う設定で、プロジェクトの再生のコマンドを動かし、結果を返す |

`replay` は、中継用の `quint` を一時ディレクトリに置いて `PATH` の先頭に足す。中継用の `quint` は、固定した版を呼び、実行方式の指定がなければ `--backend typescript` を足し、呼ばれたことを記録する。各ライブラリが Quint を探すときに使う環境変数も設定する。何も取得せず、プロジェクトのファイルを変えない。ただし、動かすコマンド自体が作るファイルは除く。

| 結果 | 意味 | 次の動作 |
|---|---|---|
| `passed` | コマンドが成功し、Quint が1回以上呼ばれた | 合格とする |
| `failed` | コマンドが失敗した | 出力を読み、状態の違いか、書き間違いなどの失敗かを見分けて直す |
| `not-run` | Quint か Node.js がない | 止めて人に聞く |
| `error` | Quint が一度も呼ばれなかったか、コマンドを始められない | 原因を直して動かし直す。合格や `not-run` として扱わない |

この道具を入れていない人は、同じ版の Quint を用意し、再生の記録にあるコマンドを直接動かせる。その方法も再生の記録に書く。

## つなぎのコードの決まり

- 本物のコードを呼び、本物の状態を読み取る。仕様の期待値を、実際の値として返さない。
- 手順ごとに、新しい状態から始める。
- 設計書の Quint のすべての操作を扱う。知らない操作は失敗にする。
- 決まりに関わる状態を、すべて比べる。比べない状態があれば、再生の記録に理由を書く。
- 再生を通すために、写しだけを書き換えない。

## 再生の記録

機能ごとに `docs/sdd/replays/<名前>.md` を1つ置く。HTML は作らない。次を書く。

- 今有効な設計書と、それが置き換えた設計書
- 写しと、つなぎのコードの場所
- 再生のコマンド、Quint とライブラリの版、手順の数と手数の上限
- 決まりごとに、再生したか、壊して試した結果。再生していない決まりは、理由と代わりの確かめ方
- 人が認めた例外と、その理由

ほかの言語で実装した場合も、再生のコマンドを「なし」として同じ文書を置く。

## 前の決まりを変えるとき

1. 新しい設計書に、変えない決まりも含めて、すべての決まりを文章と Quint で書く。前の設計書と計画は変えない。
2. 設計書を保存する前に、前の決まりを「変える」「そのまま」「なくす」に分けた一覧を人に見せ、確かめてもらう。設計書の `## Changed rules` に同じ一覧を書く。
3. 複数の前の設計書の決まりにまたがる場合は、そのすべての決まりを新しい設計書に書く。
4. 実装では、前の写しと再生を新しいものに置き換え、再生の記録の「今有効な設計書」を更新する。新しい再生も、決まりごとに壊して試す。
5. 再生がまだない前の設計書は、今の規則どおりに文章で引き継ぐ。その順番、状態、権限の決まりを変えるときは、新しい設計書で Quint を書く。

変えるつもりのない再生が不合格になったら、まず出力を読む。コードのずれなら、コードを直す。新しい決まりとぶつかっているなら、止めて「前の決まりを変えるのか、新しい決まりを直すのか」を人に聞く。

## 構成

- `scripts/quint-spec`、`scripts/sddlib/quint_spec.py`: `export` と `replay` を足す。
- `skills/sdd/references/quint-replay.md`（新規）: 対象、計画の書き方、つなぎのコード、壊して試す手順、再生の記録、止める条件。
- `skills/sdd-design/references/quint.md`: 前の決まりを変えるときの手順。
- `skills/sdd-plan/SKILL.md`、`skills/sdd-execute/`、`skills/sdd-finish/SKILL.md`、`skills/sdd/SKILL.md`: 新しい参照ファイルへ送る短い文。16,000字の上限を守るため、必要なら既存の文を参照ファイルへ移す。
- `docs/evaluations/fixtures/quint-replay/`（新規）: 3言語の見本。仕様どおりのコードと、わざとずらしたコードを持つ。
- `docs/evaluations/quint-replay.md`（新規）: 本物のライブラリで確かめた結果。
- `README.md`、`CONTEXT.md`、`tests/`、`.claude-plugin/plugin.json`。

## 確かめ方

- 自動テストは、`quint` と再生のコマンドの代わりに、決まった動作をする偽のコマンドを使い、ネットワークと AI を使わない。結果の種類、Quint が呼ばれない場合、写しの違い、上書きの拒否を、組み合わせも含めて確かめる。
- 3言語の見本を、本物の Quint と固定した版のライブラリで再生し、仕様どおりのコードと、ずらしたコードの結果を記録に残す。

## Examples

- ずれが見つかった場合: AI は「bさんが取り消した後、仕様ではdさんが入りますが、コードではaさんが入りました」と確かめ、コードを仕様に合わせて直し、もう一度再生する。仕様のほうが間違っていそうなら、止めて聞く。
- Node.js がない場合: AI は止めて、「Node.js を入れて再生する」か「今回だけ普通のテストで代える」かを聞く。
- 同時の予約がある場合: 計画に「再生できない。同時に起きるため。代わりにこのテストで確かめる」と書かれ、人が承認するかを決める。
- Go で作る場合: 計画に、再生はせず普通のテストで確かめると書かれ、完成後の記録にも残る。
- 3か月後に直す場合: AI は仕上げの前に、残っている再生を動かし、待ち順のずれを見つける。
- 定員を2人から4人に変える場合: AI は「変える：定員。そのまま：待ち順、二重予約の禁止。なくす：なし」と見せる。承認後の実装で、定員4人の再生に置き換え、待ち順と二重予約も引き続き確かめる。
- うっかりぶつかった場合: 「まとめて取り消す」機能を足したら、待ち順の再生が不合格になった。新しい決まりどおりに作ると待ち順が守れないため、AI は止めて、どちらの決まりを直すかを聞く。

## Agent decisions

- 今ある `quint-spec` コマンドに、再生用の操作を足す。理由: 同じ版の Quint で、3言語とも同じように動かすため。
- その操作は、Quint が一度も呼ばれなければエラーにする。理由: テストが1件も動いていないのに、合格に見えるのを防ぐため。
- 設計書の Quint の写しをプロジェクトに置き、設計書と同じかを機械で確かめる。理由: この道具を入れていない仲間も動かせるようにし、写しだけが古くなるのを防ぐため。
- 再生は、最大20手の手順を100通り、毎回同じ手順で試す。計画ごとに変えられる。理由: 試作では3言語とも数秒以内に終わり、同じ失敗を再現できるため。
- ライブラリの版を、試したものに固定する（Rust 0.1.2、JS/TS 4.1.0、Python 1.12.0）。理由: 更新が速く、確かめていない版がずれを見逃すのを防ぐため。
- ライブラリは開発用としてだけ足し、名前と版を計画に書く。計画の承認を、足してよいという承諾とする。理由: 利用者に配る製品には不要で、実装中に止まる回数を減らせるため。
- つなぎのコードは、その機能を作る作業の中で書く。理由: ずれに早く気づけるため。
- 再生のコマンド、版、壊して試した結果、再生していない決まりを、`docs/sdd/replays/` の短い文書に残す。理由: 後から直す AI が、どの再生を動かすか分かるようにするため。
- 仕上げの前に、そこに記録された再生をすべて動かす。小さな変更でも同じにする。理由: 後からのずれを見つけるため。
- AI を呼ぶ評価は行わない。理由: 費用がかかり、再生がずれを見つけられるかは AI なしで確かめられるため。その代わり、AI がこの手順を守るかは測らないままになる。
- 再生の記録に「今はどの設計書が有効か」を書き、置き換えたら更新する。理由: 前の設計書は書き換えないので、どれが最新かを1か所で分かるようにするため。
- 新しい設計書を作るとき、AI はこの記録を先に読み、変えようとしている決まりがないかを調べる。理由: 前の決まりを知らずに変えるのを、設計の段階で防ぐため。
- 1つの変更が前の設計書2つの決まりにまたがる場合は、両方の決まりを新しい設計書に書く。理由: 決まり同士の食い違いを、まとめて検査できるようにするため。
- 再生がまだない前の設計書は、今の規則どおりに文章で引き継ぐ。順番や状態の決まりを変えるときは、新しい設計書で Quint を書く。理由: 古い設計書をすべて Quint に直す手間をかけず、変えるところから順に広げるため。

## Quint check

- 版: Quint `0.35.1`
- 検査の種類: 全手順の検査
- 上限: 全手順の検査は10手まで、簡易検査は20手までを1万通り
- 結果: 合格（全手順）。すべての決まりが守られ、すべての場面が起きた。

## Acceptance Criteria

- `AC-01`: Rust、JS/TS、Python のそれぞれで、本物の Quint と固定した版のライブラリを使い、わざとずらしたコードの再生が、ずれた操作と状態の違いを示して不合格になり、直すと合格した記録がある。
- `AC-02`: `quint-spec export` は、設計書の Quint を元の設計書のパス付きで写しに書き、この操作で作っていないファイルを上書きしない。`--check` は、写しが設計書と違えば不合格を返し、何も書かない。どちらも設計書を変えない。
- `AC-03`: `quint-spec replay` は、固定した版の Quint でコマンドを動かし、`passed`、`failed`、`not-run`、`error` を区別して返す。コマンドが成功しても Quint が一度も呼ばれなければ `error` とし、何も取得しない。
- `AC-04`: 指示は、再生を必須とする変更を、今のコードで再生に合格するか、人が今回だけの例外を認めるまで完了にしないことを求め、後から変更したコードに前の合格や例外を使うことを認めない。
- `AC-05`: 指示は、決まりごとにコードを壊し、再生が状態の違いで不合格になることを確かめるよう求め、コンパイルの失敗や例外を、見つけたことに数えない。
- `AC-06`: 指示は、わざと壊したコードのコミットを禁じ、元に戻して再生に合格するまで完了にしないことを求める。
- `AC-07`: 指示は、対象の3言語で再生を動かせないときに、止めて理由を伝え、環境を直すか今回だけ普通のテストで代えるかを人に聞くことを求め、AI だけの判断で代えることを認めない。
- `AC-08`: 指示は、変えるつもりのない再生が新しい決まりとぶつかって不合格になったときに、人が決めるまで再生と Quint を書き換えず、完了にもしないことを求める。
- `AC-09`: 指示は、計画の `## Replay` に、決まりごとの再生の有無、再生しない理由と代わりの確かめ方、ライブラリの名前と版、再生のコマンドを書くことを求め、承認の後に見つかった再生できない決まりでは、止めて人に聞くことを求める。
- `AC-10`: 指示は、3言語以外の実装では、決まりごとに普通のテストを書き、再生していないことを計画と再生の記録に残すことを求める。
- `AC-11`: 指示は、つなぎのコードが本物のコードを呼んで本物の状態を読み取り、期待値を実際の値として返さず、知らない操作を失敗にすることを求める。
- `AC-12`: 指示は、再生のテストをプロジェクトに残して普段のテストと別のコマンドにし、再生の記録に、今有効な設計書、コマンド、版、決まりごとの結果、例外を書くことを求める。
- `AC-13`: 指示は、`sdd-finish` の前と、計画のない小さな変更の完了の前に、記録されたすべての再生を最後のコードで動かすことを求め、記録がないプロジェクトでは何も求めない。
- `AC-14`: 指示は、前の決まりを変える新しい設計書に、変えない決まりも含むすべての決まりを文章と Quint で書き、「変える」「そのまま」「なくす」の一覧を保存の前に人へ見せて `## Changed rules` に残し、実装で前の再生を置き換えることを求める。前の設計書と計画は変えない。
- `AC-15`: リポジトリの自動テストは、ネットワークと AI を使わずにすべて通り、すべての `skills/*/SKILL.md` は 16,000 文字以下である。
- `AC-16`: 承認済みの設計書と計画、HTML の規則は変更されていない。

## 未決事項

なし。
