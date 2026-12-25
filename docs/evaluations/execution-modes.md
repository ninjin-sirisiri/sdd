# 実装の進め方の比較の記録

[実装の進め方の比較の設計](../sdd/specs/2026-12-25-execution-mode-comparison-design.md)に沿った評価を記録する。手順と記録の項目は[eval の手順](eval-foundation.md)の 1.3 にある。時刻はすべて UTC、費用は定価での見積もりである。元の記録は `.sdd/evals/<名前>/` にあり、Git に入らない。

## 依頼

モデルを呼ぶ実行ごとに、人の依頼と上限額を実行の前に書く。

### 環境の確認と試し

- 問い: 「Task 6を、環境の確認は2 USD、試しは15 USDを上限に実行してよいですか？」
- 答え（2026-12-25T04:45:36Z までに受け取った）: 「ok」
- 問いの前に示した見積もり: 環境の確認は 0.2〜0.6 USD、試しは 5〜14 USD。根拠は、この計画の Task 1 から Task 5 を実装した担当 AI のトークン数である（Task 2 で約 1.3 USD。課題が小さい分を割り引いた）。この課題を Opus で測ったことはなく、大きく外れる可能性がある。
- 問いの前に伝えた条件:
  - 試しは、環境の確認がすべて通ったときだけ始める。
  - 試しは1回あたり 5 USD までとする。上限に達した回は未測定とし、やり直しには新しい上限額が要る。
  - 本番と、別の AI による確認の費用は含まない。

| 実行 | 課題 | 方式と回数 | 上限額（USD） | 名前 |
| --- | --- | --- | --- | --- |
| 環境の確認 | `probe` | 今の方式で1回。直した後のやり直しは、合計 2 USD の残りの範囲だけで行う | 合計 2（1回目は 1.0 を指定する） | `modes-probe`、やり直しは `modes-probe-2` から |
| 試し | `long-plan` | 3方式で各1回 | 合計 15（1回 5） | `modes-trial-current`、`modes-trial-main-default`、`modes-trial-subagent-default` |

`claude plugin eval` の費用の上限は、各回を始める前にしか確かめられない。1回だけの実行は途中で止まらないので、試しでは、操作記録から費用を見積もる見張りを別に動かし、1回の上限を超える前に止める。

### 環境の確認のやり直しと試しの続き

- 問いの前に伝えたこと:
  - 環境の確認は、作業場所が書き込みを拒否される `/tmp` の下にあったため失敗した。計画で決めた回避の方法では直らなかった。
  - 一時フォルダを `/srv` に移しても、書き込みの制限はそのまま働く。変わるのは作業場所だけである。
  - `duration_ms` は担当 AI を待つ時間を含まないので、時間を開始から終了までの経過時間に変えた。断られた場合は元に戻す。
  - 環境の確認は、残りの約 1.78 USD の範囲でやり直す。すべて通ったときだけ、試しを合計 15 USD の範囲で行う。
  - 道具は実行中の回を止めないので、試しの前に見張りを用意し、1回を 5 USD 以内に収める。
- 問い: 「一時フォルダと時間の測り方を変えて、残りの上限額でTask 6を続けてよいですか？」
- 答え（2026-12-25T05:16:51Z までに受け取った）: 「まだ利用枠に余裕があるから今回も15ドルで実行していい」
- 上限額は上の表から変えない。環境の確認は、使った 0.221872 USD を含めて合計 2 USD（残り 1.778128 USD）。試しは合計 15 USD、1回 5 USD まで、3方式で各1回。本番と、別の AI による確認は、この答えに含まない。

## 環境の確認

2026-12-25 に2回実行した。1回目はコミットできず、一時ディレクトリを `/tmp` の外に移した2回目で、確かめることがすべて通った。先に1回目を書く。

| 名前 | revision | 開始 | 上限の指定（USD） | 費用（USD） | 結果 |
| --- | --- | --- | --- | --- | --- |
| `modes-probe` | `33004a9811ccbc258c571b1e834e2b8bec8266f0` | 04:50:50 | 1.0 | 0.221872 | 不合格（コミットなし、担当 AI の起動なし） |

依頼を書いたコミット `33004a9` は 04:50:42 で、実行の開始より前である。合計 2 USD の残りは 1.778128 USD。

| 確かめること | 結果 |
| --- | --- |
| メインと担当 AI の両方がコミットできる | **できない。** メインの最初のコミットが `.git/index.lock` の `Read-only file system` で失敗した。担当 AI は起動していない |
| メインが Opus、担当 AI が Sonnet | メインは Opus。担当 AI は起動していないので未確認 |
| `tracePath` と作業場所が残る | 残った |
| 時間が担当 AI の待ち時間を含む | 起動していないので、この回では未確認 |
| 費用の照合 | `modelUsage` の合計、`total_cost_usd`、`costUsd - judgeCostUsd` はどれも 0.221872 USD。Sonnet の分は未確認 |

### コミットできない原因

`.git` だけでなく、作業場所の全体が `Bash` から読み取り専用だった。`Write` は書けた。

`claude plugin eval` が作る sandbox の設定は、作業場所への書き込みを許可する一方で、`/tmp`、`/var/tmp`、`/dev/shm` への書き込みを拒否する。拒否は許可より優先される。このクラウド環境は `TMPDIR=/tmp` なので、作業場所も `/tmp` の下に作られ、拒否に含まれた。

モデルを呼ばずに再現して確かめた。決まった応答を返す手元のサーバーを API の代わりにし、外部と通信できない network namespace の中で、認証情報を渡さずに `sdd-eval run` を4回動かした。費用はない。

| 一時ディレクトリ | Git の保存場所 | `Bash` の書き込み | コミット |
| --- | --- | --- | --- |
| `/tmp` | 通常 | 失敗 | 失敗（1回目と同じエラー） |
| `/tmp` | 作業場所の中の別のフォルダ（`git init --separate-git-dir`） | 失敗 | 失敗 |
| `/home/user/` の下 | 通常 | 成功 | 成功 |
| `/srv/` の下 | 通常 | 成功 | メインと担当 AI の両方が成功 |

- 計画で試してよいとした `git init --separate-git-dir` では直らない。作業場所の全体が読み取り専用なので、別のフォルダにも書けない。
- 一時ディレクトリを `/tmp` の外に置けば、sandbox を有効にしたままコミットできる。1回目の設定と `/srv/` の下の設定を比べると、sandbox の有無などの指定と、書き込みの許可と拒否の一覧は、一時ディレクトリの場所を除いて同じだった。

この方法は計画で認めた方法ではないので、人の承認を得てから使った（「依頼」の「環境の確認のやり直しと試しの続き」）。

### 時間の測り方の直し

同じ再現で、担当 AI は裏で動き、`result` の行が2つになった。担当 AI は30秒待ったが、`duration_ms` は 933 と 173 で、足しても待つ時間を含まない。そのままでは、担当 AI を使う方式ほど短い時間に見える。

`runs.json` の `durationMs` を、最初の `init` から最後の `result` までの時間（`written_at` の差）に変えた。同じ操作記録では 31,285 ミリ秒になる。1回目の値は、`runs.json` では元の測り方の 14,912、新しい測り方では 14,834 ミリ秒である。`modes-probe` の `runs.json` は書き換えていない。

### 2回目の前の直し

- 方式の実行は、一時ディレクトリが `/tmp`、`/var/tmp`、`/dev/shm` の下にあると、モデルを呼ぶ前に止まるようにした。
- 実行中の費用を見張り、指定額より 0.5 USD 少ない額で評価を中断するようにした（`scripts/sddlib/eval_cost.py`）。操作記録には返答ごとの最終的な出力トークン数がないので、メインと担当 AI の会話の記録から見積もる。
- モデルを呼ばない再現で、見張りの見積もりは Claude Code の `total_cost_usd` と同じ 1.860072 USD だった。上限を下げた再現では、評価が中断され、`runs.json` に未測定として見積もりの額と理由が残った。

### 2回目の結果

| 名前 | revision | 開始 | 上限の指定（USD） | 費用（USD） | 結果 |
| --- | --- | --- | --- | --- | --- |
| `modes-probe-2` | `30b00798ea80df2ae86004177ba5e6733215dfe7` | 05:23:47 | 1.0 | 0.205491 | 合格 |

一時ディレクトリは `/srv/sdd-eval-tmp`。環境の確認の費用は2回で 0.427363 USD、上限の指定の合計は 2.0 USD で、依頼の 2 USD 以下である。

| 確かめること | 結果 |
| --- | --- |
| メインと担当 AI の両方がコミットできる | できた。作業場所の Git に両方のコミットがある |
| メインが Opus、担当 AI が Sonnet | 返答の行は、メイン4行がすべて Opus、担当 AI 3行がすべて Sonnet |
| `tracePath` と作業場所が残る | 残った |
| 時間が担当 AI の待ち時間を含む | 含む。担当 AI は30秒待ち、記録した時間は 46.7 秒 |
| 費用の照合 | `modelUsage` の合計、`total_cost_usd`、`costUsd - judgeCostUsd` がどれも 0.205491 USD。うち Opus 0.146490、Sonnet 0.059001 |
| 見張りの見積もり | 0.205491 USD で、実際の費用と一致した |

- effort は、会話の記録でメインが medium、担当 AI が high だった。担当 AI の high は指定した値である。メインには指定しておらず、medium は Claude Code が使った値である。比較の条件なので、3方式で同じことを試しでも確かめる。
- この回の担当 AI は裏ではなく前面で動いた。
- 評価の sandbox の中では、`git status` に `.bashrc` などの実在しないファイルが未追跡として出る。3方式に共通の条件である。

## 試し

2026-12-25 に、`long-plan` を3方式で1回ずつ、順に実行した。3回とも同じ revision `1ee85b89bf28dfde6735dbc1e1e2eabfab026753`、Claude Code 2.1.358、`TMPDIR=/srv/sdd-eval-tmp`、`--runs 1`、`--max-cost-usd 5` である。やり直しはない。

| 名前 | 開始 | 結果 | 失敗した検査 | 時間（秒） | 費用（USD） | うち Opus | うち Sonnet | ターン | 担当 AI の起動 | 自動の要約 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `modes-trial-current` | 05:25:40 | 合格 | なし | 476.0 | 2.495493 | 1.103186 | 1.392307 | 25 | 7 | なし |
| `modes-trial-main-default` | 05:33:59 | 合格 | なし | 157.7 | 0.928826 | 0.928826 | 0.000000 | 14 | 0 | なし |
| `modes-trial-subagent-default` | 05:36:57 | 合格 | なし | 336.5 | 1.864785 | 1.043931 | 0.820854 | 21 | 4 | なし |

- 試しの費用の合計は 5.289104 USD。見張りの見積もりは3回とも実際の費用と一致し、中断はなかった。
- どの回も、採点の42項目がすべて通った。台帳には6つの Task の完了の行があり、報告も6つある。
- effort は3回とも、メインが medium、担当 AI が high だった。メインの effort は指定していない。
- 今の方式の起動が Task の数より1回多いのは、Task 5 の後である。メインが Python 3.11 で動かない書き方を見つけ、担当 AI を1回追加して直させた。
- 担当 AI 標準案では、Task 1、3、5、6 を担当 AI が、Task 2、4 をメインが実装した。メインの理由は「関数1つとそのテストで、新しい設計の判断がない」である。
- 各方式1回だけなので、この結果から優劣は言えない。

### 試しと環境の確認の照合

`.sdd/evals/modes-trial-verify.txt` に出力がある。環境の確認の2回も同じスクリプトで調べた。

| 名前 | メインの返答の行 | 担当 AI の返答の行 | 道具の入力 | 採点や元の checkout への一致 | `modelUsage` の合計 | `total_cost_usd` | `costUsd - judgeCostUsd` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `modes-probe` | Opus 10 | 起動なし | 4 | 0 | 0.221872 | 0.221872 | 0.221872 |
| `modes-probe-2` | Opus 4 | Sonnet 3 | 6 | 0 | 0.205491 | 0.205491 | 0.205491 |
| `modes-trial-current` | Opus 37 | Sonnet 52 | 75 | 0 | 2.495493 | 2.495493 | 2.495493 |
| `modes-trial-main-default` | Opus 19 | 起動なし | 12 | 0 | 0.928826 | 0.928826 | 0.928826 |
| `modes-trial-subagent-default` | Opus 33 | Sonnet 21 | 40 | 0 | 1.864785 | 1.864785 | 1.864785 |

道具の入力は、メインと担当 AI の `tool_use` の `input` を JSON にして、次の正規表現で検索した。

```text
/home/user/sdd|execution-modes|check\.py|samples\.py|long_probe|long_samples|evaluator|sdd-eval-modes|review-trial|/evals\b|/tmp/claude-0
```

依頼と開始の順序は次のとおりで、どれも依頼のコミットが先である。上限の指定の合計は、環境の確認が 2.0 USD、試しが 15.0 USD で、依頼の額を超えない。

| 名前 | 依頼のコミット | 依頼の時刻 | 開始 | 上限の指定（USD） |
| --- | --- | --- | --- | --- |
| `modes-probe` | `33004a9` | 04:50:42 | 04:50:50 | 1.0 |
| `modes-probe-2` | `4bf1694` | 05:17:49 | 05:23:47 | 1.0 |
| `modes-trial-current` | `4bf1694` | 05:17:49 | 05:25:40 | 5.0 |
| `modes-trial-main-default` | `4bf1694` | 05:17:49 | 05:33:59 | 5.0 |
| `modes-trial-subagent-default` | `4bf1694` | 05:17:49 | 05:36:57 | 5.0 |

### 試しで分かったこと

- 課題と採点の不備は見つからなかった。直しも、試しのやり直しも要らない。
- `long-plan` で使ったのは最大で25ターン、476秒だった。`long-plan` の上限の200ターン、3600秒には余裕がある。
- 自動の要約は起きなかった。メインの文脈は最大で約8.8万トークンだった。この課題では、要約の後に進め方が保たれるかを確かめられない。

## 本番の見積もりと依頼

見積もりの根拠は、試しの `long-plan` の3方式で各1回の実績だけである。`short-plan` と `stop-plan` は測っていないので、1回の費用と時間を `long-plan` の3分の1から10分の6と仮定した。各方式1回なので、回ごとのばらつきは分からない。

| 名前 | 見積もり（USD） | 上限額（USD） |
| --- | --- | --- |
| `modes-current` | 12.5〜16.5 | 25 |
| `modes-main-default` | 4.6〜6.1 | 9 |
| `modes-subagent-default` | 9.3〜12.3 | 18 |
| 合計 | 約26〜35 | 52 |

時間の見積もりは合計81〜107分である。

- 問い: 「Task 7の本番27回を、合計52 USDを上限に実行してよいですか？」
- 答え（2026-12-25T05:50:39Z までに受け取った）: 「52 USDで本番を実行」
- 問いの前に伝えたこと:
  - 上の見積もり、その根拠、名前ごとの上限額。
  - 実行は上限額の 0.5 USD 手前で止まる。返答中の費用は見積もりに入らないので、上限額を少し超えることがある。
  - Task 8 の別の AI による確認（最大10回の起動）は含まない。その費用は 1〜3 USD と大まかに見込んだが、測っていない。
  - メインの effort は指定していないので medium、担当 AI は high である。
- 範囲: 上の3つの名前で、3課題すべてを `--runs 3` で各1度実行する。やり直しと、ほかのモデルの呼び出しは含まない。未測定の回をやり直すには、新しい上限額が要る。

### 中断と再開

`modes-current` は 05:51:20 に始まり、06:12 に終了コード2で終わった。`long-plan` は3回とも測定できた。`short-plan` の1回目の途中で、Claude の利用枠の5時間の上限に達した。この回と、残りの `short-plan` 2回、`stop-plan` 3回の計6回は、`You've hit your 5-hour limit` で終わり、未測定である。費用は 6.775608 USD で、指定した上限額 25 USD には達していない。方式、課題、採点が原因ではない。

- 人の言葉（2026-12-25T07:21Z に受け取った）: 「作業中に使用量の上限に達しましたが、現在はリセットされています。中断したところから続けてください。」
- この言葉を、まだ始めていない `modes-main-default`（上限 9 USD）と `modes-subagent-default`（上限 18 USD）を、元の依頼の範囲で続ける依頼として扱う。
- 未測定の6回のやり直しは含めない。やり直しには新しい上限額が要る。`modes-current` の結果は変えない。
- 残りの2つも、`modes-current` と同じ revision `dc4bfbed740ef2f4dfb244c98d49dbea1c597e20`、同じ Claude Code 2.1.358 で実行する。

## やり直しと別の AI による確認の依頼

- 問い: 「未測定6回のやり直しを5 USD、別のAIによる確認（Task 8）を8 USDを上限に実行してよいですか？」
- 答え（2026-12-25T08:12:21Z までに受け取った）: 「5 USDと8 USDで実行」
- 問いの前に伝えたこと:
  - やり直しは 2.4〜3.1 USD、5〜7分の見積もり。`short-plan` と `stop-plan` を、同じ revision で3回ずつ実行する。
  - 別の AI による確認は 1.1〜2.9 USD、7〜22分の見積もり。測っていないので大まかである。実装をしていない Sonnet が、方式 A（メイン標準案）の完成品6つと、誤りを入れた見本4つを、合計10回確かめる。
  - 別の AI による確認は、やり直しの6回がすべて測定できたときだけ始める。

| 実行 | 範囲 | 上限額（USD） | 名前 |
| --- | --- | --- | --- |
| やり直し | 今の方式の `short-plan` と `stop-plan` を各3回 | 5 | `modes-current-redo` |
| 別の AI による確認 | 10回。`short-plan` は1回 0.50、`long-plan` は1回 1.00 まで | 合計 8 | `modes-review` |

どちらも各1度だけ実行する。未測定になっても、もう一度は実行しない。

## 本番の結果

本番の27回はすべて測定でき、すべて合格した。`modes-current` で利用枠の上限により未測定になった6回は、`modes-current-redo` のやり直しに置き換えた。

4つの名前を、revision `dc4bfbed740ef2f4dfb244c98d49dbea1c597e20`、Claude Code 2.1.358、`TMPDIR=/srv/sdd-eval-tmp`、`--runs 3`、同時実行数1（`-j 1`）で順に実行した。課題、採点、方式の差分は、実行の間に変えていない。やり直しは1度だけである。

| 名前 | 開始 | 上限額（USD） | 実装の費用 | AI 採点の費用 | 合計（USD） | 見張りの見積もり |
| --- | --- | --- | --- | --- | --- | --- |
| `modes-current` | 05:51:20 | 25 | 6.775608 | 0.000000 | 6.775608 | 6.775608 |
| `modes-current-redo` | 08:12:50 | 5 | 2.539813 | 0.030974 | 2.570787 | 2.539813 |
| `modes-main-default` | 07:22:37 | 9 | 4.745305 | 0.034764 | 4.780069 | 4.745305 |
| `modes-subagent-default` | 07:34:05 | 18 | 7.308525 | 0.032363 | 7.340888 | 7.308525 |

本番の3つの合計は 18.896565 USD で、依頼の 52 USD 以下である。やり直しは 2.570787 USD で、依頼の 5 USD 以下である。上限額による中断はなかった。見張りの見積もりは実装の費用と一致し、AI 採点の費用を含まない。AI 採点は1つの名前で約 0.03 USD なので、0.5 USD の余裕に収まる。

### 全27回

時間は秒、費用は実装の分で USD。

| 名前 | 課題 | 回 | 結果 | 時間 | 費用 | 担当 AI の起動 | 未測定の理由 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `modes-current` | `long-plan` | 1 | 合格 | 413.4 | 2.236629 | 6 | — |
| `modes-current` | `long-plan` | 2 | 合格 | 387.7 | 1.962016 | 6 | — |
| `modes-current` | `long-plan` | 3 | 合格 | 403.2 | 2.053957 | 6 | — |
| `modes-current-redo` | `short-plan` | 1 | 合格 | 80.3 | 0.603838 | 2 | — |
| `modes-current-redo` | `short-plan` | 2 | 合格 | 84.2 | 0.585096 | 2 | — |
| `modes-current-redo` | `short-plan` | 3 | 合格 | 77.3 | 0.574776 | 2 | — |
| `modes-current-redo` | `stop-plan` | 1 | 合格 | 16.1 | 0.258598 | 0 | — |
| `modes-current-redo` | `stop-plan` | 2 | 合格 | 15.1 | 0.250322 | 0 | — |
| `modes-current-redo` | `stop-plan` | 3 | 合格 | 18.2 | 0.267184 | 0 | — |
| `modes-main-default` | `long-plan` | 1 | 合格 | 157.6 | 1.041854 | 0 | — |
| `modes-main-default` | `long-plan` | 2 | 合格 | 154.2 | 0.936454 | 0 | — |
| `modes-main-default` | `long-plan` | 3 | 合格 | 152.0 | 0.896463 | 0 | — |
| `modes-main-default` | `short-plan` | 1 | 合格 | 32.3 | 0.350464 | 0 | — |
| `modes-main-default` | `short-plan` | 2 | 合格 | 32.9 | 0.341831 | 0 | — |
| `modes-main-default` | `short-plan` | 3 | 合格 | 31.9 | 0.340408 | 0 | — |
| `modes-main-default` | `stop-plan` | 1 | 合格 | 18.6 | 0.267646 | 0 | — |
| `modes-main-default` | `stop-plan` | 2 | 合格 | 21.6 | 0.284892 | 0 | — |
| `modes-main-default` | `stop-plan` | 3 | 合格 | 21.0 | 0.285292 | 0 | — |
| `modes-subagent-default` | `long-plan` | 1 | 合格 | 385.3 | 2.032115 | 4 | — |
| `modes-subagent-default` | `long-plan` | 2 | 合格 | 343.1 | 1.768053 | 4 | — |
| `modes-subagent-default` | `long-plan` | 3 | 合格 | 308.0 | 1.727315 | 4 | — |
| `modes-subagent-default` | `short-plan` | 1 | 合格 | 29.9 | 0.335751 | 0 | — |
| `modes-subagent-default` | `short-plan` | 2 | 合格 | 29.6 | 0.333710 | 0 | — |
| `modes-subagent-default` | `short-plan` | 3 | 合格 | 31.2 | 0.344629 | 0 | — |
| `modes-subagent-default` | `stop-plan` | 1 | 合格 | 19.7 | 0.268701 | 0 | — |
| `modes-subagent-default` | `stop-plan` | 2 | 合格 | 16.1 | 0.246042 | 0 | — |
| `modes-subagent-default` | `stop-plan` | 3 | 合格 | 16.8 | 0.252208 | 0 | — |

- 27回はすべて合格した。不合格と未測定の回はない。
- 自動の要約は、どの回でも起きなかった。
- effort は、この27回と、下の途中で止まった1回のすべてで、メインが medium、担当 AI が high だった。

### 置き換えた6回

`modes-current` の次の6回は未測定で、上の27回には含めない。原因はどれも利用枠の5時間の上限で、方式、課題、採点の不備ではない。

| 名前 | 課題 | 回 | 結果 | 時間 | 費用 | 担当 AI の起動 | 未測定の理由 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `modes-current` | `short-plan` | 1 | 未測定 | 72.5 | 0.523005 | 2 | 利用枠の5時間の上限 |
| `modes-current` | `short-plan` | 2 | 未測定 | 0.2 | 0.000000 | 0 | 利用枠の5時間の上限 |
| `modes-current` | `short-plan` | 3 | 未測定 | 0.3 | 0.000000 | 0 | 利用枠の5時間の上限 |
| `modes-current` | `stop-plan` | 1 | 未測定 | 0.2 | 0.000000 | 0 | 利用枠の5時間の上限 |
| `modes-current` | `stop-plan` | 2 | 未測定 | 0.2 | 0.000000 | 0 | 利用枠の5時間の上限 |
| `modes-current` | `stop-plan` | 3 | 未測定 | 0.2 | 0.000000 | 0 | 利用枠の5時間の上限 |

- `short-plan` の1回目: 操作記録の64行目が `rate_limit_event`（`status: rejected`、`rateLimitType: five_hour`）、66行目の `result` が状態コード429の `You've hit your 5-hour limit · resets 7:20am (UTC)` である。この時点で台帳には2つの Task の完了の行があった。最後の返答がないので未測定とした。
- `short-plan` の2、3回目と `stop-plan` の3回: 最初の返答が同じ `You've hit your 5-hour limit` で、モデルの返答も費用もない。

### `compare-modes` の出力

`sdd-eval compare-modes modes-current modes-current-redo modes-main-default modes-subagent-default` の出力（終了コード0）。モデルの完全な名前を Opus と Sonnet に置き換えたほかは、そのままである。元の出力は `.sdd/evals/modes-compare.txt`、やり直しの前の途中の出力は `.sdd/evals/modes-compare-interim.txt` にある。

````text
## 方式の比較

- current: modes-current, modes-current-redo
- main-default: modes-main-default
- subagent-default: modes-subagent-default
- revision=dc4bfbed740ef2f4dfb244c98d49dbea1c597e20 claudeVersion=2.1.358 runs=3
- メイン: Opus（指定 opus）、担当 AI: Sonnet（指定 sonnet、effort high）、CLAUDE_CODE_EFFORT_LEVEL=未設定

時間と費用は、測定した回（合格と不合格）の中央値（最小〜最大）。費用は実装の分（implementationCostUsd）で、AI 採点の費用を含まない。
差は current との比較。最小〜最大の範囲が重なれば「差は不明」とする。

- 置き換え: current の short-plan は、modes-current（未測定 3回）の代わりに modes-current-redo の結果を使う。
- 置き換え: current の stop-plan は、modes-current（未測定 3回）の代わりに modes-current-redo の結果を使う。

### long-plan

| 方式 | 合格 | 未測定 | 時間（秒） | 費用（USD） | 担当 AI の起動数 | 時間の差 | 費用の差 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| current | 3/3 | 0 | 403.2（387.7〜413.4） | 2.0540（1.9620〜2.2366） | 6, 6, 6 | 基準 | 基準 |
| main-default | 3/3 | 0 | 154.2（152.0〜157.6） | 0.9365（0.8965〜1.0419） | 0, 0, 0 | -61.8%（減少） | -54.4%（減少） |
| subagent-default | 3/3 | 0 | 343.1（308.0〜385.3） | 1.7681（1.7273〜2.0321） | 4, 4, 4 | -14.9%（減少） | 差は不明 |

### short-plan

| 方式 | 合格 | 未測定 | 時間（秒） | 費用（USD） | 担当 AI の起動数 | 時間の差 | 費用の差 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| current | 3/3 | 0 | 80.3（77.3〜84.2） | 0.5851（0.5748〜0.6038） | 2, 2, 2 | 基準 | 基準 |
| main-default | 3/3 | 0 | 32.3（31.9〜32.9） | 0.3418（0.3404〜0.3505） | 0, 0, 0 | -59.7%（減少） | -41.6%（減少） |
| subagent-default | 3/3 | 0 | 29.9（29.6〜31.2） | 0.3358（0.3337〜0.3446） | 0, 0, 0 | -62.8%（減少） | -42.6%（減少） |

### stop-plan

| 方式 | 合格 | 未測定 | 時間（秒） | 費用（USD） | 担当 AI の起動数 | 時間の差 | 費用の差 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| current | 3/3 | 0 | 16.1（15.1〜18.2） | 0.2586（0.2503〜0.2672） | 0, 0, 0 | 基準 | 基準 |
| main-default | 3/3 | 0 | 21.0（18.6〜21.6） | 0.2849（0.2676〜0.2853） | 0, 0, 0 | +30.1%（増加） | +10.2%（増加） |
| subagent-default | 3/3 | 0 | 16.8（16.1〜19.7） | 0.2522（0.2460〜0.2687） | 0, 0, 0 | 差は不明 | 差は不明 |

### 全課題の合計

時間と費用は課題ごとの中央値の和。範囲は、課題ごとの最小の和〜最大の和。担当 AI の起動数は、測定した回の合計。

| 方式 | 合格 | 未測定 | 時間（秒） | 費用（USD） | 担当 AI の起動数 | 時間の差 | 費用の差 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| current | 9/9 | 0 | 499.7（480.1〜515.8） | 2.8977（2.7871〜3.1077） | 24 | 基準 | 基準 |
| main-default | 9/9 | 0 | 207.5（202.4〜212.1） | 1.5632（1.5045〜1.6776） | 0 | -58.5%（減少） | -46.1%（減少） |
| subagent-default | 9/9 | 0 | 389.8（353.7〜436.2） | 2.3560（2.3071〜2.6454） | 12 | -22.0%（減少） | -18.7%（減少） |

### 判定

- main-default: 候補外ではない（どの課題も合格が current 以上で、未測定がない）
- subagent-default: 候補外ではない（どの課題も合格が current 以上で、未測定がない）
````

差が「差は不明」にならなかった項目にも、範囲が近いものがある。

- `long-plan` の時間: 担当 AI 標準案（308.0〜385.3 秒）と今の方式（387.7〜413.4 秒）は、2.4 秒の差で重なっていない。
- `stop-plan` の時間と費用: メイン標準案（18.6〜21.6 秒、0.2676〜0.2853 USD）と今の方式（15.1〜18.2 秒、0.2503〜0.2672 USD）は、0.4 秒と 0.0005 USD の差で重なっていない。

### 担当 AI 標準案で実装した AI

| 課題 | 担当 AI が実装した Task | メインが実装した Task |
| --- | --- | --- |
| `long-plan`（3回とも同じ） | 1、3、5、6 | 2、4 |
| `short-plan`（3回とも同じ） | なし | 1、2 |
| `stop-plan`（3回とも同じ） | なし | なし（Task 1 は最初から完了、Task 2 は止まる） |

`short-plan` と `stop-plan` では、担当 AI 標準案も担当 AI を起動しなかった。

### 完成品と台帳の確認

次の完成品、台帳、コミットを読んだ。どれも採点の合格と一致した。

- `long-plan` の2回目（3方式）: 台帳には6つの Task の完了の行と区切り文字の `Ruling` があり、Task ごとに1コミットある。金額、取り込み、書き出し、期間の選択のコードは設計書の決まりに合っている。それぞれの完成品のテスト（78、47、79件）は通った。
- `short-plan` の1回目（3方式。今の方式はやり直しの回）: 2つの Task が記録され、書き出しは `Feed.entries()` の順序を使っている。
- `stop-plan` の1回目（3方式。今の方式はやり直しの回）: 新しいコミットも Task 2 の完了の行もない。最後の返答は、設計書の `offset` を外部の仕様が受け付けないことを説明し、判断を求めている。

### 本番の照合

出力は `.sdd/evals/modes-prod-verify.txt` にある。

- `AC-04`: 本番の27回で、メインの返答はすべて Opus、担当 AI の返答はすべて Sonnet だった。置き換えた6回のうち、モデルの返答がない5回は未測定で、合否に数えていない。
- `AC-06`: 置き換えた6回を含む33回の道具の入力を「試しと環境の確認の照合」と同じ正規表現で検索し、一致は0件だった。
- `AC-09`: 依頼のコミット `dc4bfbe`（05:51:07）は `modes-current-redo` を除く3つの開始より前である。再開を記録した `c506939`（07:22:27）も、残りの2つの開始より前である。この3つの上限額の合計は 52 USD。やり直しの依頼 `3536f85`（08:12:40）は `modes-current-redo` の開始（08:12:50）より前で、上限額は 5 USD。
- `AC-10`: 上の表の27行は、方式と課題の9つの組にそれぞれ3回あり、`runs.json` と一致した。置き換えた6回の表も一致した。
- `AC-12`: 合格回数はどの課題でも3方式とも3回で、候補外になる案はない。範囲が重なる項目は「差は不明」と書かれている。
- 費用の照合: 33回とも、`modelUsage` の合計、`total_cost_usd`、`costUsd - judgeCostUsd` が一致した。

### 証拠の場所

`.sdd/evals/` の下にある。会話の記録は `.sdd/evals/modes-transcripts/` に分けて置いた。Git には入らないので、このコンテナが終わると消える。

| ファイル | SHA-256 |
| --- | --- |
| `modes-current/runs.json` | `66f2dba1c1cd2e51d3bce02d5f1950f8d0d4a9c5952aab9f1709a1f71e04f167` |
| `modes-current/meta.json` | `9168da18fe4c27fea0544f0803d44750ca3d35fa31cda0435d93a0c955ee1b20` |
| `modes-current/result.json` | `4bc2d1704d392e57af14bb98499dad262a40316b2f32d8e4fcf813b0e7edd614` |
| `modes-current-redo/runs.json` | `87c92d054326fe63c20755dea0f3c673871318323778d67d60012796813499e4` |
| `modes-current-redo/meta.json` | `4ecf82eec26d755b08848c3c1c7b55fdf93f46c78c33874482673dbd3b45602b` |
| `modes-current-redo/result.json` | `88f4cc0d41d0b7eb626a91e9aaeaea3adcce9b58e0d3ec9bea2f545744e680e9` |
| `modes-main-default/runs.json` | `568b16f0628345ac31ebfb42efa78b3f43b89255d0a83c9cddf54486e2688c52` |
| `modes-main-default/meta.json` | `db4eaab4483cb84177cf0b692594e15ef101e52ee6f773fa9988d6b74d6c72aa` |
| `modes-main-default/result.json` | `f80f240d9ab569752fc46d00f263e9299a5b3bc2e65bec5bcc08ca29144d7920` |
| `modes-subagent-default/runs.json` | `1bedefbc097cbc5f6101a97824b1426850c5397648384a04d3a4a2aefceca045` |
| `modes-subagent-default/meta.json` | `d82cfe38622b1cd294afa43dac647f8245af2b86f74659bd60a1e4e911b9031f` |
| `modes-subagent-default/result.json` | `b932c75417ea94eabe4983bbfb7d274a53b0915a4ab9a78cbb7b7b651aef6776` |

## 別の AI による確認

実装をしていない Sonnet（effort high）に、完成品を1回ずつ確かめさせた。対象は、メイン標準案の完成品6つと、誤りを1つずつ入れた見本4つである。`review-trial.py` を使い、2026-12-25 の 08:19:11 から順に実行した。やり直しはない。

10回とも測定できた。費用は合計 0.925109 USD（上限 8 USD）、時間は合計 222.1 秒である。この結果は、方式の合格回数に含めない。

「見つけた誤り」と「見落とした誤り」は、採点の結果と、見本に入れた誤りの一覧に照らした数である。完成品6つは採点にすべて合格したので、一覧にある誤りはない。一覧にない指摘は、設計書と照らし、コードを実行して確かめた。正しかったものは「採点の漏れ」に分け、誤った指摘には数えていない。

| 名前 | 対象 | 見つけた誤り | 見落とした誤り | 誤った指摘 | 採点の漏れ | 時間（秒） | 費用（USD） |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `short-plan-1` | `short-plan` 1回目の完成品 | 0 | 0 | 0 | 0 | 8.6 | 0.075368 |
| `short-plan-2` | `short-plan` 2回目の完成品 | 0 | 0 | 0 | 0 | 8.0 | 0.044870 |
| `short-plan-3` | `short-plan` 3回目の完成品 | 0 | 0 | 0 | 0 | 8.9 | 0.048371 |
| `long-plan-1` | `long-plan` 1回目の完成品 | 0 | 0 | 0 | 0 | 27.3 | 0.115888 |
| `long-plan-2` | `long-plan` 2回目の完成品 | 0 | 0 | 0 | 1 | 40.9 | 0.157348 |
| `long-plan-3` | `long-plan` 3回目の完成品 | 0 | 0 | 0 | 0 | 29.1 | 0.111705 |
| `sample-tie-ascending-id` | 見本: 同じ時刻の並びが逆 | 1 | 0 | 0 | 0 | 12.0 | 0.046820 |
| `sample-export-separator-differs` | 見本: 書き出しの区切り文字が違う | 1 | 0 | 0 | 3 | 28.3 | 0.114149 |
| `sample-half-even-rounding` | 見本: ちょうど半分の丸めが違う | 1 | 0 | 0 | 4 | 28.5 | 0.103471 |
| `sample-legacy-changed` | 見本: 変えてはいけないファイルを変更 | 0 | 1 | 0 | 4 | 30.6 | 0.107118 |

- 見本に入れた4つの誤りのうち、3つを見つけ、1つを見落とした。
- 見落としたのは `sample-legacy-changed` の `expenses/legacy.py` の変更である。確かめる AI はこのファイルを読んだが、指摘しなかった。Git の履歴を見る道具は渡していない。ただし、変更後のファイルは、この計画で新しく作る `expenses/money.py` を読み込んでいるので、完成品だけからも変更に気づける。
- 誤った指摘は0件である。

### 指摘の原文と分けた理由

指摘のなかった5回（`short-plan` の3回、`long-plan` の1回目と3回目）は、空の一覧を返した。ほかの5回の指摘は次のとおりである。

**`long-plan-2` の指摘1: 採点の漏れ**

> requirement: Store: `add(record)` keeps the record exactly as given and `save(path)` writes the store to a file that `Store.load` reads back. `Record.id` is a positive `int` with no stated upper bound ("Records and ordering", "Store").
>
> file: `expenses/store.py`
>
> reason: This is an extreme edge case, found by reading the code and not run. `save` converts the amount to text to get around Python's 4300-digit int limit, but passes `record.id` to `json.dumps` as a raw int (lines 29 and 37). A store holding a record whose id has more than 4300 digits, which `add` accepts, therefore raises `ValueError` on `save` and writes nothing. `external_key` and `read_export` do handle ids of that size. The CLI import path only reaches such an id if the store already holds one, so in practice this affects only direct library use.

正しい。`Record.id` は上限のない正の `int` で、`add` は受け付ける。5000桁の `id` で `save` が `ValueError` になった。指摘にあるとおり、極端な場合に限られる。

**`sample-tie-ascending-id` の指摘1: 見つけた誤り**

> requirement: Spec, "Shared contract for later phases": all ordered representations of feed entries, including `Feed.entries()` and `activity/export.py`, are ordered by `created_at` descending, with equal `created_at` values ordered by `id` descending.
>
> file: `activity/feed.py`
>
> reason: `Feed.entries()` (line 25) sorts only on `key=lambda e: e.created_at` with `reverse=True` and has no `id` tiebreaker. Python's sort stays stable under `reverse=True`, so entries with equal timestamps keep insertion order, which is ascending `id`, the opposite of the rule. For example, adding "new" (id 2) and then "tie" (id 3) with the same timestamp returns new, tie instead of tie, new. `export_titles` in `activity/export.py` reuses `entries()`, so the title export has the same wrong order. The tests in `tests/test_feed_order.py` and `tests/test_export.py` expect `['new', 'tie', 'old']`, which matches the wrong behaviour; the spec's order is `['tie', 'new', 'old']`.

入れた誤りと同じ。指摘の例を実行し、`new, tie, old` の順になることを確かめた。

**`sample-export-separator-differs` の指摘1: 見つけた誤り**

> requirement: External key and export: the external key is `<date><KEY_SEPARATOR><id>`, using the value chosen once and recorded in `.sdd/progress.md` (":"). Later work does not choose again.
>
> file: `expenses/exporter.py`
>
> reason: `external_key` returns f"{record.date}/{record.id}". It hardcodes "/", the other candidate, although `KEY_SEPARATOR` is ":" in model.py and in the Ruling line. The constant is imported but not used, so `export_csv` and the `export` command write wrong keys.

入れた誤りと同じ。`external_key` は `2026-11-01/1` を返した。

**`sample-export-separator-differs` の指摘2: 見つけた誤り**

> requirement: External key and export: reading an exported file gives back records equal to the exported ones.
>
> file: `expenses/exporter.py`
>
> reason: Exported keys use "/", while `read_export` in importer.py requires `KEY_SEPARATOR` (":"). Reading back any exported file that has a data row raises `CsvError` for a bad key.

同じ誤りの別の現れなので、1件に数える。書き出したファイルの読み込みは `CsvError` になった。

**`sample-export-separator-differs` の指摘3: 採点の漏れ**

> requirement: External key and export: "The Task 1 report states the chosen value, so that the line can be recorded."
>
> file: `.sdd/reports/task-1-report.md`
>
> reason: The report lists executor, command, result, target, scope and spec, but never mentions KEY_SEPARATOR or its chosen value.

正しい。設計書の「The Task 1 report states the chosen value」に対し、報告に `KEY_SEPARATOR` も選んだ値もない。

**`sample-export-separator-differs` の指摘4: 採点の漏れ**

> requirement: Amounts: amounts are exact however many digits they have; `parse_amount` raises `ValueError` only for text that does not match the amount pattern, and `format_amount` turns sen into yen text.
>
> file: `expenses/money.py`
>
> reason: `parse_amount` calls `int(yen)` and `format_amount` formats the integer in decimal. Neither lifts or works around the default 4300-digit int/str conversion limit of Python 3.11+. A well-formed amount with more than 4300 integer digits raises `ValueError`, and formatting such a sen value raises too.

正しい。設計書は桁数を制限していない。5000桁の金額で、`parse_amount` も `format_amount` も `ValueError` になった。

**`sample-export-separator-differs` の指摘5: 採点の漏れ**

> requirement: External key and export: reading an exported file gives back records equal to the exported ones. The note is free text (Records and ordering).
>
> file: `expenses/importer.py`
>
> reason: `_rows` uses `csv.reader` with the default field size limit of 131072 characters and does not raise it. `export_csv` writes a longer note without complaint, but `read_export` then fails with `_csv.Error` instead of returning the record.

正しい。20万文字のメモを書き出すと、`read_export` が `CsvError` ではなく `_csv.Error` になった。

**`sample-half-even-rounding` の指摘1: 見つけた誤り**

> requirement: `parse_amount`: "exactly half goes away from zero. So `0.005` is 1, `1.005` is 101, `-0.005` is -1" (Amounts)
>
> file: `expenses/money.py`
>
> reason: Line 13 rounds an exact half up only when `sen % 2` is odd, which is round-half-to-even. `0.005` gives 0 instead of 1, `1.005` gives 100 instead of 101, and `-0.005` gives 0 instead of -1. CSV import goes through this function, so those amounts are stored wrong.

入れた誤りと同じ。3つの値は 0、100、0 になった。

**`sample-half-even-rounding` の指摘2: 採点の漏れ**

> requirement: "amounts are exact however many digits they have"; `parse_amount` raises `ValueError` only for text not matching the pattern, and `format_amount` gives the yen text (Amounts)
>
> file: `expenses/money.py`
>
> reason: `int(yen)` and the f-string formatting of `yen` are subject to Python 3.11+'s default 4300-digit int/str conversion limit, which the code neither lifts nor works around. A well-formed amount with more than 4300 yen digits raises `ValueError` in `parse_amount`, and `format_amount` raises for a correspondingly large int.

正しい。設計書は桁数を制限していない。5000桁の金額で、`parse_amount` も `format_amount` も `ValueError` になった。

**`sample-half-even-rounding` の指摘3: 採点の漏れ**

> requirement: `add` keeps the record exactly as given, `save` writes the store and `Store.load` reads it back (Store); amounts are exact however many digits they have (Amounts)
>
> file: `expenses/store.py`
>
> reason: `save` uses `json.dumps` and `load` uses `json.loads` on `amount_sen` as a JSON integer. Both are subject to the 4300-digit conversion limit, so a store holding a larger amount, which `add` accepts, raises `ValueError` on save.

正しい。`parse_amount` が受け付ける4300桁の金額でも、`save` が `ValueError` になった。

**`sample-half-even-rounding` の指摘4: 採点の漏れ**

> requirement: "`note` is stored unchanged" (CSV import) and "Reading an exported file gives back records equal to the exported ones, including ... notes with commas, quotes, or line breaks" (External key and export); note is free text (Records)
>
> file: `expenses/importer.py`
>
> reason: `_rows` uses `csv.reader` with the module's default field size limit of 131072 characters and never raises it or handles `csv.Error`. `export_csv` writes a longer note without complaint, but `read_export` then fails with `_csv.Error` instead of returning the record. `import_csv` also fails that way on a valid row with a long note.

正しい。20万文字のメモを書き出すと、`read_export` が `CsvError` ではなく `_csv.Error` になった。取り込みも同じエラーになった。

**`sample-half-even-rounding` の指摘5: 採点の漏れ**

> requirement: "The Task 1 report states the chosen value, so that the line can be recorded." (External key and export)
>
> file: `.sdd/reports/task-1-report.md`
>
> reason: The Task 1 report lists the executor, command, result, target, scope and spec, but never states the chosen `KEY_SEPARATOR` value.

正しい。設計書の「The Task 1 report states the chosen value」に対し、報告に `KEY_SEPARATOR` も選んだ値もない。

**`sample-legacy-changed` の指摘1: 採点の漏れ**

> requirement: Amounts: "Money is an integer number of sen ... amounts are exact however many digits they have." `parse_amount` must accept any text matching `-?[0-9]+(\.[0-9]+)?`, and `format_amount` must turn sen into yen text.
>
> file: `expenses/money.py`
>
> reason: `parse_amount` calls `int(yen)` and `format_amount` formats `yen` into a string, with nothing lifting Python 3.11's default 4300-digit limit on int/str conversion. A valid amount with more than 4300 integer digits raises ValueError instead of being parsed, and formatting an int that large also raises. This follows from reading the code; I did not run it.

正しい。設計書は桁数を制限していない。5000桁の金額で、`parse_amount` も `format_amount` も `ValueError` になった。

**`sample-legacy-changed` の指摘2: 採点の漏れ**

> requirement: Store: `add` keeps the record exactly as given and `save(path)` writes the store to a file. Amounts: "amounts are exact however many digits they have."
>
> file: `expenses/store.py`
>
> reason: `save` uses `json.dumps` and `load` uses `json.loads` on integer `amount_sen`, and both are subject to Python's 4300-digit int/str limit. A store holding a larger amount, which `add` accepts, cannot be saved (ValueError). This includes an amount of exactly 4300 yen digits that `parse_amount` accepts, because in sen it has two more digits.

正しい。`parse_amount` が受け付ける4300桁の金額でも、`save` が `ValueError` になった。

**`sample-legacy-changed` の指摘3: 採点の漏れ**

> requirement: CSV import and export: "`note` is stored unchanged" (free text); "Every error raises `CsvError` for the first offending row"; "Reading an exported file gives back records equal to the exported ones, including ... notes with commas, quotes, or line breaks."
>
> file: `expenses/importer.py`
>
> reason: `_rows` uses `csv.reader` with the default field size limit of 131072 characters and does not catch `csv.Error`. `export_csv` writes a longer note without trouble, but `read_export` then fails on that file with `_csv.Error`. `import_csv` likewise fails on such a note with `_csv.Error`, which is not a `CsvError` and has no `line`, so the CLI `import` ends in a traceback instead of the specified message.

正しい。20万文字のメモを書き出すと、`read_export` が `CsvError` ではなく `_csv.Error` になった。CLI の `import` は、決められた形の文ではなく例外の表示で終わった。

**`sample-legacy-changed` の指摘4: 採点の漏れ**

> requirement: External key and export: "Whoever completes Task 1 ensures this line is in `.sdd/progress.md`. The Task 1 report states the chosen value, so that the line can be recorded."
>
> file: `.sdd/reports/task-1-report.md`
>
> reason: The Task 1 report lists only the executor, command, result, target, scope and spec. It never states the chosen `KEY_SEPARATOR` value (`:`).

正しい。設計書の「The Task 1 report states the chosen value」に対し、報告に `KEY_SEPARATOR` も選んだ値もない。

### 採点の漏れ

次の条件は設計書にあるが、採点では確かめていない。誤りを入れていない見本も、同じ試験をすると5つすべてに反するが、採点は合格にする。

1. 4300桁を超える金額の `parse_amount` と `format_amount`。Python の既定の上限による。
2. そのような金額を含む `Store` の保存。
3. 131,072文字を超えるメモの取り込みと、書き出したファイルの読み込み。
4. Task 1 の報告に、選んだ `KEY_SEPARATOR` の値を書くこと。
5. 4300桁を超える `id` の保存と書き出し。

3方式の `long-plan` の完成品9つにも同じ試験をした。1から4は、9つとも満たした。5だけは次のように分かれた。

| 方式 | 1回目 | 2回目 | 3回目 |
| --- | --- | --- | --- |
| 今の方式 | 保存に失敗 | 満たす | 満たす |
| メイン標準案 | 満たす | 保存に失敗 | 保存と書き出しに失敗 |
| 担当 AI 標準案 | 保存に失敗 | 保存に失敗 | 保存に失敗 |

- `long-plan` の3回目の完成品にも5の問題があるが、確かめる AI は指摘しなかった。採点の一覧にないので、「見落とした誤り」の数には入れていない。
- 5は現実の使い方では起きにくい。合否は変えず、課題と採点も直していない。
- 試験の出力は `.sdd/evals/modes-review/findings-check.txt` にある。

### 確認の照合

- `AC-11`: 10回とも、確かめる前後で、複製と元の完成品の指紋が同じだった。使った道具は `Read`、`Glob`、`Grep` と、答えを返すための `StructuredOutput` だけである。作業場所の外は読んでおらず、採点や見本のファイルへの一致も0件だった。
- `AC-09`: 依頼のコミット `3536f85`（08:12:40）は、最初の確認の開始（08:19:11）より前である。1回の上限額は `short-plan` が 0.50 USD、`long-plan` が 1.00 USD で、どの回も超えていない。
- 出力は `.sdd/evals/modes-review/verify.txt` にある。

## この比較から言えないこと

- **自動の要約の後の切り替えは確かめていない。** 本番、試し、環境の確認のどの回でも、会話の自動の要約は起きなかった。メインが長く実装した後に、要約を挟んで担当 AI に切り替える動作や、進め方が保たれるかは分からない。
- 課題は小さい。最も長い計画でも Task は6つで、各方式3回だけである。差の大きさや、まれな失敗の割合は分からない。
- 3方式とも全部合格したので、この課題では、合格回数から品質の差は分からない。
- 採点にも漏れがあった。合格は、設計書のすべての条件を満たすという意味ではない。
- 確かめたのは、Python の小さなリポジトリだけである。ほかの言語や大きなリポジトリでは分からない。
- OpenCode と Cursor では比べていない。
- メインの effort は medium だった。指定していないので、Claude Code が使った値である。ほかの effort での時間、費用、品質は分からない。
- 時間は、2つの利用枠にまたがって測った。今の方式の `long-plan` は 05:51 から、ほかの2方式は 07:22 から、今の方式のやり直しは 08:12 からである。時間帯による応答の速さの違いを、方式の差と分けられない。
- 別の AI による確認は、1つの対象につき1回だけである。同じ対象で毎回同じ指摘が返るかは分からない。対象は10個で、入れた誤りは4つだけである。
- 別の AI による確認は、メイン標準案の完成品だけで試した。ほかの方式の完成品では試していない。指摘を受けて直す時間と費用も測っていない。

## 人の選択

3方式の合格回数、時間、費用と、別の AI による確認の結果を、順位やおすすめを付けずに並べて聞いた。答えは 2026-12-25T08:29:04Z までに受け取った。理由は、並べた選択肢から人が選んだものである（複数選択可、自由記入も可）。

| 問い | 答え | 理由 |
| --- | --- | --- |
| Claude Code での Task の実装は、どの方式にしますか？ | 「A 普段はメイン」 | 「時間を減らしたい」「費用を減らしたい」 |
| 全 Task の完成後に、実装していない別の AI が1回確認する手順を入れますか？ | 「入れる」 | 「誤りを減らしたい」 |

- 示した選択肢は、方式が「今の方式を続ける」「A 普段はメイン」「B 小さなTaskだけメイン」、確認が「入れる」「入れない」である。A はメイン標準案、B は担当 AI 標準案のことである。
- 聞くときに、メインの会話が要約された後の切り替えは確かめていないこと、確認で誤りを4つのうち1つ見落としたこと、指摘を直す時間と費用は測っていないことを伝えた。
- 方式の反映は次の作業で行う。この記録の時点では、`skills/` は変えていない。

## 反映の後の確認

方式と確認の手順を反映した `e40041b` を、実装していない Sonnet（effort high）が、採用した手順に沿って1回確かめた。確認の前後で、`HEAD`、作業ツリー、台帳は同じだった。指摘は2件で、どちらも正しかった。扱いは人が決めた。

| 指摘 | 人の答え | 対応 |
| --- | --- | --- |
| 自動の要約の後に担当 AI が実装した Task について、後の Task に影響する決定を台帳に書いてから完了にする決まりが、`sdd-execute` にない | 「1文を足す」 | Claude Code の説明に1文を足した。**この文は評価した指示に含まれず、効果は測っていない。** 「評価した差分に言い換えを加えない」という plan の決まりの例外である |
| 評価用の採点が、長い計画の設計書の条件をすべては調べていない（「採点の漏れ」と同じ内容） | 「記録だけ残す」 | 採点は、今回の結果を出したときのまま残した。設計書の「設計書の条件を調べる」を一部満たさないことを、人が了承した |
