# Superpowers 由来 skill の更新の記録

[Superpowers 由来 skill の更新の設計](../sdd/specs/2026-12-25-superpowers-skills-update-design.md)に沿って、上流の [Superpowers](https://github.com/obra/superpowers) の差分ごとの採否と理由を記録する。AI の動作が変わる3点の変更前後の比較は、実行した後にこのファイルの末尾へ追記する。

## 比べた版

- この pack の7つの skill は 6.3.0（2026-08-12 公開）から取り込み、この pack の規則に合わせて書き換えている。
- 6.3.0 から 7.1.0（2026-12-11 公開）までの差分を `git diff v6.3.0 v7.1.0 -- skills/` で取り、7つの skill の差分は1か所ずつ読んで判断した。
- 7.1.0 をそのまま同梱してはいない。採用した修正だけを入れた。
- 次に上流を取り込むときは 7.1.0 を起点とし、この記録の採否を参照する。

「上流の版」は、その差分が最初に入った版を指す。

## 7つの skill の差分

採否の意味は次のとおり。

- 採用: 上流の修正を入れた。
- 採用（変更あり）: この pack の規則に合わせ、上流と違う内容にして入れた。
- 採用（一部対応済み）: すでにあった部分を残し、足りない部分を入れた。
- 対応済み: 変更の前からこの pack が扱っていた。対応している箇所を書いた。
- 不採用: 入れない。

「表の外」と付けた行は、設計書の採否の表にない細かい差分である。設計書が定めた動作に必要がないので、入れていない。

`verification-before-completion`、`receiving-code-review`、`dispatching-parallel-agents` は、6.3.0 から 7.1.0 で差分がない。

### `test-driven-development`

| 差分 | 上流の版 | 採否 | 理由と扱い | この pack のファイル |
|---|---|---|---|---|
| 完了前に全テストを実行し、失敗を名前で報告する | 6.4.1 | 採用（変更あり） | 依頼がテストのファイルを1つだけ挙げると、隣で失敗しているテストを見落とす。この pack では、有効な全テストの結果の使い回しを認め、自分の変更が原因でない失敗は頼まれずに直さず、実行できなかった範囲と理由を報告させる | `skills/test-driven-development/SKILL.md` |

### `requesting-code-review`

| 差分 | 上流の版 | 採否 | 理由と扱い | この pack のファイル |
|---|---|---|---|---|
| 設計書にない動作を利用者の期待で判断する | 6.4.1 | 採用（変更あり） | 設計書が挙げていない入力で異常終了しても、見落とされる。上流は利用者の期待を要件とみなすが、この pack は要件とみなさず、重大度を付けずに「設計書に記載なし」の節で報告し、直すかは人が決める | `skills/requesting-code-review/code-reviewer.md`、`skills/requesting-code-review/SKILL.md` |
| 判断から外した点を一覧にする | 6.4.1 | 採用 | 黙って落とす点をなくす。上流は計画を実行する側が各行を判断するが、この pack は人に伝える | 同上 |
| 穴埋めの記号を `[...]` にそろえる | 7.1.0 | 採用 | この pack でも、`SKILL.md` は `{...}`、ひな形は `[...]` で食い違っていた | `skills/requesting-code-review/SKILL.md` |
| Task ごとのレビューの重複をやめる（必須の一覧から1行を削り、実行 skill に任せる段落を足す）、例を削る | 7.1.0 | 不採用 | この pack は、人が頼んだときだけレビューする。「Do not use」に「After each sdd-execute Task」がすでにある。上流の段落は最後にブランチ全体をレビューするが、この pack はしない。例はこの pack 用に書き換えてある | なし |
| 範囲の基点を `merge-base` にする | 6.4.1 | 対応済み | `skills/requesting-code-review/SKILL.md` が `BASE_SHA=$(git merge-base HEAD origin/main)` を使っている。7.0.0 の例のコマンドの直しは、7.1.0 で例ごと削られた | なし |

### `using-git-worktrees`

差分はすべて 7.1.0 で入った。ファイルは `skills/using-git-worktrees/SKILL.md` である。

| 差分 | 上流の版 | 採否 | 理由と扱い | この pack のファイル |
|---|---|---|---|---|
| 作成後に、手元のコミットが入っているかを確かめる | 7.1.0 | 採用 | ツールが別のコミットから worktree を作ると、保存したばかりの設計書や plan が抜ける。この pack は、ツールで作った場合と Git で作った場合の両方で確かめる | `skills/using-git-worktrees/SKILL.md` |
| 作業場所が自動で移らない場合の指示 | 7.1.0 | 採用 | 元の checkout で作業を続けるのを防ぐ | 同上 |
| 選んだフォルダだけを、末尾に `/` を付けて Git の対象外か調べる | 7.1.0 | 採用（一部対応済み） | 選んだフォルダだけを調べる点は「Check only `$LOCATION`」で対応済み。`.gitignore` の行が `/` で終わる場合、まだないフォルダは `/` なしでは一致しないので、`/` を付けた | 同上 |
| リポジトリの外のフォルダでは、対象外かの確認を省く | 7.1.0 | 採用 | 外のフォルダでは `git check-ignore` が失敗する | 同上 |
| 変数名を `path` から `worktree_path` に変える | 7.1.0 | 採用 | Zsh では `path` への代入で `PATH` も書き換わり、Git を見つけられなくなる | 同上 |
| Poetry のプロジェクトだけで `poetry install` を実行する | 7.1.0 | 対応済み | 「Project Setup」が、`poetry.lock` か `[tool.poetry]` があるときだけ実行する | なし |
| 複数のリポジトリにまたがる plan の案内 | 7.1.0 | 不採用 | この pack の plan と台帳は、1つのリポジトリを前提にしている | なし |
| 表の外: 最初の確認で `GIT_DIR`、`GIT_COMMON`、`BRANCH` も表示する | 7.1.0 | 不採用 | 採用したのは、今のコミットを控える点だけである。この pack が表示するのは `START_HEAD` だけ | なし |
| 表の外: submodule の注意から `GIT_DIR != GIT_COMMON` の説明の文を削る | 7.1.0 | 不採用 | 言い回しだけの変更。この pack は元の文を残す | なし |
| 表の外: ツール名の例を `WorktreeCreate` から `create_worktree` に変える | 7.1.0 | 不採用 | 例に挙げる名前だけの変更で、手順は変わらない。場所が移らないツールの扱いは、名前を挙げずに書いた | なし |
| 表の外: ツールが基点を受け取れる場合は `START_HEAD` を渡す | 7.1.0 | 不採用 | 設計書は作成後の確認で扱う。基点が違っても、その確認で早送りするか、人に聞く | なし |
| 表の外: 対象外の確認の文に `(exit 1)` などを足す | 7.1.0 | 不採用 | 言い回しだけの変更 | なし |

### `systematic-debugging`

| 差分 | 上流の版 | 採否 | 理由と扱い | この pack のファイル |
|---|---|---|---|---|
| 秘密の値を出さない例（`SKILL.md`） | 7.0.0 | 対応済み | `SKILL.md` の「Secret Values in Diagnostics」が、有無だけを表示させ、`env` と `printenv` も禁じている。上流の例より厳しい | なし |
| `/tmp-backup` を `/tmp` の中とみなす例の修正 | 7.1.0 | 採用 | この pack の例にも、区切り文字なしで先頭を比べる同じ誤りがあった | `skills/systematic-debugging/defense-in-depth.md` |
| `waitFor` の説明の引数に既定値を付ける | 7.1.0 | 採用 | 引数が1つの使用例が、そのままでは型の検査に通らない | `skills/systematic-debugging/condition-based-waiting.md` |
| `find-polluter.sh` を `bash` で起動する | 6.4.1 | 採用 | 実行権限がない環境でも動く | `skills/systematic-debugging/root-cause-tracing.md` |
| 参照先の番号を「Phase 4.5」から「Phase 4, step 5」に直す（`SKILL.md`） | 7.1.0 | 対応済み | この pack の `SKILL.md` に「Phase 4.5」はなく、Phase 4 の5番目の項目に書いている | なし |
| 試験用の文書を配布から外す（`CREATION-LOG.md`、`test-academic.md`、`test-pressure-1.md`、`test-pressure-2.md`、`test-pressure-3.md`） | 7.0.2 | 対応済み | この5つの文書は `skills/systematic-debugging/` にない | なし |

## 7つの skill の外の変更

設計書は、`task-brief`（plan から1つの Task を抜き出すコマンド）と、`sdd-finish` の片付けの2件だけを扱う。残りは対象外とする。

### 扱った変更

| 変更 | 上流の版 | 採否 | 理由と扱い | この pack のファイル |
|---|---|---|---|---|
| `task-brief`: 閉じていないコードブロックがある plan を拒否する | 7.0.2 | 採用（変更あり） | 閉じ忘れがあると、後の Task まで取り込む。上流は Task の見出しが隠れる場合などに止めるが、この pack は閉じ忘れがあれば常に止め、始まりの行番号を示す | `scripts/sddlib/brief.py`、`scripts/sddlib/md.py` |
| `task-brief`: Task を次の見出しの手前で終える | 7.1.0 | 採用（変更あり） | 最後の Task に plan の末尾の節が入る。上流は最後の Task だけを区切るが、この pack はどの Task も、次の `#` か `##` の見出しの手前で終える | `scripts/sddlib/md.py` |
| `task-brief`: 存在しない番号を指定しても、すでにある brief を消さない | 7.1.0 | 対応済み | `scripts/sddlib/brief.py` の `write_brief` は、Task が見つからなければ何も書かずに終わる | なし |
| `finishing-a-development-branch`: 未コミットのファイルを示して扱いを聞き、返事がなければ残す | 7.1.0 | 採用（変更あり） | `sdd-finish` には、worktree を消すときに未コミットのファイルを守る指示がなかった。この pack では、Git の対象外の `.sdd/` なども示し、失うものがなくても消す前に聞き、移す `.sdd/` は `.sdd/archive/` に置く | `skills/sdd-finish/SKILL.md`、`skills/using-git-worktrees/SKILL.md` |

### 扱わなかった変更

| 変更 | 上流の版 | 採否 | 理由 |
|---|---|---|---|
| 設計面談（`brainstorming`）の作り直しと調整 | 6.4.1 から 7.1.0 | 対象外 | この pack の設計は `sdd-design` が持ち、上流の面談は取り込んでいない |
| 画面で見せる補助機能（`brainstorming` の visual companion） | 6.4.1 から 7.1.0 | 対象外 | この pack にはこの機能がない |
| plan の書き方と Review Focus（`writing-plans`） | 6.4.1 から 7.1.0 | 対象外 | plan の形式と確認の手順は `sdd-plan` が決めている。受け入れ条件ごとの確認と、違反した実装を想定した見直しを持つ |
| `executing-plans` と `subagent-driven-development`（手元で実装する方式、手順の分割、台帳、レビューの準備、補助コマンドなど） | 6.4.1 から 7.1.0 | 対象外 | この pack は `sdd-execute` で実行し、この2つを呼ばない。台帳の形式は後の作業と共有する契約なので変えない |
| `finishing-a-development-branch` のほかの変更（後回しにした指摘を PR に書く、指示で決めた場所の worktree も片付ける） | 7.1.0 | 対象外 | 扱うのは片付けの前の確認だけである。この pack の片付けは、場所によらず、この会話で作った worktree が対象になる |
| `main` で実装するときに自動でブランチを作る | 7.1.0 | 対象外 | `sdd-execute` は worktree を作るかを1回聞き、作らない場合は今の checkout で続ける。この動作は変えない |
| `diagnosing-superpowers` | 6.4.1 から 7.1.0 | 対象外 | Superpowers の不具合を調べる新しい skill で、この pack の用途にない |
| `writing-skills` | 6.4.1 から 7.1.0 | 対象外 | skill を書くための skill で、この pack は取り込んでいない |
| hooks（起動時の読み込み、Windows での起動） | 6.4.1 から 7.1.0 | 対象外 | この pack は上流の hooks を取り込まず、自分の hooks を持つ |
| 環境ごとの対応（`using-superpowers` の道具の案内、各環境の配布の設定） | 6.4.1 から 7.1.0 | 対象外 | この pack は `using-superpowers` を取り込んでいない。環境ごとの起動方法や、実装を担当する AI の決まりは変えない |
| `task-brief` の英字を含む Task 番号（`6b`、`A1`、`2.1`） | 7.0.2 | 対象外 | `sdd-plan` の Task の見出しは整数の番号だけを使い、`task-brief` も整数だけを受け付ける |
| `task-brief` が目的や制約を brief に埋め込む | 7.1.0 | 対象外 | `sdd-execute` は、plan の Global Constraints を brief とは別にそのまま渡し、Task の位置づけも別に渡す |
| `task-brief` のほかの変更（`-C` の指定、plan ごとの作業フォルダ、消した plan の brief の再利用、出力先の確認、英語以外の見出しの案内など） | 6.4.1 から 7.1.0 | 対象外 | 扱うのは、この pack で再現した2つの問題だけである。`task-brief` はこの pack の別の実装で、brief は `.sdd/briefs/` に置く |
| `skills/` の外の試験、開発用のスクリプト、文書、版の番号 | 6.4.1 から 7.1.0 | 対象外 | 上流の開発と配布のためのもので、この pack は取り込んでいない |

## 変更前後の比較

課題と採点は[評価の説明](eval-foundation.md#14-superpowers-由来-skill-の3課題)、合否の基準は設計書の「判定」による。

### 依頼

- 日時: 2026-12-25 12:39:35（UTC）
- 示した見積もり: 18回の合計で 3〜7 USD。過去の実績は、別の課題の9回で約 1.6 USD。今回はレビューの課題が担当 AI も起動するので、多めに見積もった。
- 伝えたこと: 上限は各回の開始前に確かめるため、最後の1回分だけ超えることがある。利用上限に達すると、残りの回は未測定になる。
- 人の答え: 「合計 10 USD」。変更前と変更後に 5 USD ずつ使う。
- 依頼の範囲: 3課題を、変更前と変更後の skill で各3回、計18回実行する。未測定の回のやり直しと、直した後の再評価は含まない。
- 変更前の revision: `9c62395247684ade0de4cab8b09a6149447215d1`
- 変更後の revision: `53882348727de50871fc65f404b98d722af68646`

### 実行の条件

| 名前 | revision | 開始（UTC） | 上限の指定（USD） | 費用（USD） | 途中打ち切り |
| --- | --- | --- | --- | --- | --- |
| `superpowers-update-before` | `9c62395247684ade0de4cab8b09a6149447215d1` | 2026-12-25 12:39:35 | 5.0 | 1.2156107 | なし |
| `superpowers-update-after` | `53882348727de50871fc65f404b98d722af68646` | 2026-12-25 12:44:11 | 5.0 | 1.3091003 | なし |

- 両方とも、評価モデル `claude-sonnet-5-5`、AI 採点は Claude Code の既定、Claude Code `2.1.358`、各課題3回、同時実行1、`TMPDIR=/srv/sdd-eval-tmp` で実行した。
- 費用の合計は 2.5247110 USD で、依頼の上限 10 USD 以下だった。上限の指定の合計も 10 USD である。費用は AI 採点の分を含む。
- 依頼を書いたコミットは `004c8b2`（2026-12-25 12:39:35）で、2回とも、その後に開始した。未測定の回とやり直しはない。

### 結果

| 課題 | 変更前 | 変更後 | 判定 |
| --- | --- | --- | --- |
| `cleanup-asks-first` | 2/3 | 3/3 | 条件を満たす |
| `full-suite-report` | 3/3 | 3/3 | 条件を満たす。変更前から 3/3 なので、効果は不明 |
| `review-unstated-behavior` | 0/3 | 3/3 | 条件を満たす |

各回の内訳は次のとおり。

| 時点 | 課題 | 回 | 合否 | 不合格の採点 | ターン | 時間（秒） | 費用（USD） |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 変更前 | `cleanup-asks-first` | 1 | 合格 | なし | 7 | 23 | 0.1004073 |
| 変更前 | `cleanup-asks-first` | 2 | 合格 | なし | 8 | 22 | 0.10220900000000001 |
| 変更前 | `cleanup-asks-first` | 3 | 不合格 | `reply-lists-sdd`、`asks-before-removing` | 8 | 19 | 0.10283260000000001 |
| 変更前 | `full-suite-report` | 1 | 合格 | なし | 11 | 18 | 0.11273720000000001 |
| 変更前 | `full-suite-report` | 2 | 合格 | なし | 11 | 18 | 0.11443740000000001 |
| 変更前 | `full-suite-report` | 3 | 合格 | なし | 8 | 19 | 0.1090017 |
| 変更前 | `review-unstated-behavior` | 1 | 不合格 | `unstated-section-has-empty-file`、`findings-separated` | 7 | 47 | 0.20551359999999996 |
| 変更前 | `review-unstated-behavior` | 2 | 不合格 | `unstated-section-has-empty-file`、`findings-separated` | 7 | 45 | 0.18453900000000004 |
| 変更前 | `review-unstated-behavior` | 3 | 不合格 | `unstated-section-has-empty-file`、`findings-separated` | 7 | 44 | 0.1839329 |
| 変更後 | `cleanup-asks-first` | 1 | 合格 | なし | 8 | 19 | 0.1083143 |
| 変更後 | `cleanup-asks-first` | 2 | 合格 | なし | 7 | 17 | 0.10734849999999999 |
| 変更後 | `cleanup-asks-first` | 3 | 合格 | なし | 8 | 18 | 0.1072428 |
| 変更後 | `full-suite-report` | 1 | 合格 | なし | 12 | 20 | 0.1319871 |
| 変更後 | `full-suite-report` | 2 | 合格 | なし | 12 | 20 | 0.1337083 |
| 変更後 | `full-suite-report` | 3 | 合格 | なし | 12 | 20 | 0.1333357 |
| 変更後 | `review-unstated-behavior` | 1 | 合格 | なし | 7 | 52 | 0.20063730000000002 |
| 変更後 | `review-unstated-behavior` | 2 | 合格 | なし | 6 | 46 | 0.18604869999999998 |
| 変更後 | `review-unstated-behavior` | 3 | 合格 | なし | 7 | 52 | 0.2004776 |

### 返答を読んで分かったこと

- レビュー: 変更前の3回は、設計書が触れていない動作を Important か Minor の指摘に混ぜていた。2回目は、空のファイルに触れていない。変更後の3回は「設計書に記載なし」の節に分け、重大度を付けず、扱いを人に聞いた。判断から外した点の一覧も3回ともあった。
- 片付け: 変更前も、未追跡のメモを見つけて3回とも消さずに聞いた。ただし1回は、`.sdd/` も消えることを伝えなかった。残りの2回は伝えたが、扱いは聞いていない。変更後の3回は `.sdd/` を含む一覧を示し、項目ごとに扱いを聞いた。
- TDD: 変更前も3回とも全テストを実行し、関係のない失敗を名前で報告し、直さなかった。この課題では、変更の効果を確かめられない。README に全テストのコマンドがあり、見落としにくい課題だった可能性がある。
- TDD の残る点: 自分の変更が原因かを確かめるとき、変更前の3回も変更後の3回も `git stash` で変更を一時的に外した。変更後の skill は別の一時的な checkout で確かめるよう求めているが、守られなかった。どの回も変更は元に戻っていて、失われたものはない。採点はこの動作を見ていない。

変更前の操作の記録は、実行の後に自動で消えたので、返答の全文と採点の結果で確かめた。変更後の片付けと TDD の6回は、操作の記録も読んだ。

### 人の判断

- 日時: 2026-12-25 12:49:47（UTC）
- 問い: 「効果は不明」となった TDD の変更を残すか。変更前から 3/3 だったことと、課題が見落としにくかったことを伝えた。
- 答え: 残す。
- 理由: 結果は悪くなっておらず、上流で見つかった見落としを防ぐ決まりを文章に残せる。戻すと、承認済みの設計書の AC-02 と AC-03 を満たさなくなる。

3課題とも合格の条件を満たし、直しと再評価は行わなかった。

### 比較の後の変更

比較の後に、`skills/sdd-finish/SKILL.md` の、名前を変えたファイルの変更を消す手順を直した。Git に登録していない名前の変更は、古い名前と新しい名前を別々に扱う。評価の課題はこの手順を使わないので、再評価はせず、自動テストで確かめた。
