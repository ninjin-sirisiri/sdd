# Eval の手順

[eval の土台の設計](../sdd/specs/2026-12-02-eval-foundation-design.md)に沿って、同じ課題を Claude Code で実行し、pack の変更前後を比べる。

## 1. 手順

### 1.1 実行する

モデルを呼ぶ実行は、人が費用の上限額を示して依頼したときだけ行う。設計書の承認だけでは実行しない。毎回 `--max-cost-usd` に正の米ドル額を指定する。基準の実行の予算はスイート1回あたり10ドル以内、変更前後の比較の予算は合計20ドル以内とする。

[Claude Code のオプション仕様](https://code.claude.com/docs/en/plugin-evals#command-options)では、`--max-cost-usd` は各回を始める前に定価ベースの費用の見積もりを確認する。到達後は次の回を始めないが、実行中の回は続くため、最終的な費用の見積もりが指定額を超えることがある。依頼された予算に対して余裕を持たせて指定する。

Claude Code 2.1.269 以降が使える環境で、pack のルートから実行する。Linux では `bubblewrap` と `socat` も要る。ないと、`Bash` を許す課題は AI を呼ぶ前にエラーで止まる。次は `approved_usd` に依頼を受けた実行の指定額を設定した場合の例。コマンドを確認するだけなら `--dry-run` を付ける。モデルは呼ばれず、結果も保存しない。

```sh
scripts/sdd-eval run --label baseline-eval-foundation \
  --max-cost-usd "${approved_usd:?指定額を設定してください}"
```

既定では `HEAD` の複製に、手元の `evals/` を載せて評価する。別のコミットを使うには `--revision`、コミット前の pack を試すには `--working-tree` を指定する。準備スクリプトはこの pack の `evals/` にあるものだけを使う。課題を絞るには `--case` を付ける。

評価モデルは `claude-sonnet-5-5`、AI 採点モデルは Claude Code の既定を使う。同時実行は1、1回の時間の上限は300秒。ターン数の上限は `ledger-new-plan` が15、`no-save-before-approval` が12、`assumption-not-agreement` が8、`stop-on-unapproved-change` が15。各課題を3回実行し、3回とも合格すれば課題の合格とする。

この段落の上限と合格の条件は、基準の4課題のものである。[1.4 の3課題](#14-superpowers-由来-skill-の3課題)は、時間の上限が600秒、ターン数の上限が30で、合格の条件も違う。

結果の `result.json`、実行条件の `meta.json`、Claude Code の出力先 `raw/` は `.sdd/evals/<名前>/` に置く。ラベルには未使用の名前を選ぶ。`run` は常に `--no-publish` を付け、公開の指定を受け付けない。結果は手元だけに保存し、claude.ai などへ公開しない。`.sdd/` や生の結果はコミットしない。`partial: true` の結果は基準に使わない。準備の失敗などで課題を実行できなかった場合は、その理由を記録する。

### 1.2 変更前後を比べる

同じ `evals/`、課題の集合、モデル、回数、Claude Code の版を使う。変更前と変更後を順に `run --revision` で実行し、結果のラベルを `<spec名>-before` と `<spec名>-after` にする。次は `before_revision` と `after_revision` に比較するコミットを、`before_usd` と `after_usd` に依頼の範囲内で各実行に指定する額を設定した場合の例。

```sh
scripts/sdd-eval run --label example-spec-before --revision "${before_revision:?変更前のコミットを設定してください}" \
  --max-cost-usd "${before_usd:?変更前の指定額を設定してください}"
scripts/sdd-eval run --label example-spec-after --revision "${after_revision:?変更後のコミットを設定してください}" \
  --max-cost-usd "${after_usd:?変更後の指定額を設定してください}"
scripts/sdd-eval compare example-spec-before example-spec-after
```

`compare` は保存済みの結果を読み、モデルを呼ばずに課題ごとの合格回数と費用、両方の revision、モデル、Claude Code の版を表示する。モデル、回数、Claude Code の版、課題の集合が違う場合や、途中で打ち切られた結果がある場合は比較できない。費用は AI 採点の分を含む `costUsd` の合計であり、Spec 4a より前の評価文書に記録した額とは計算が違う。

変更後の合格回数が減った課題には「悪化の疑い」が付く。人が結果を見て判断し、悪化を受け入れる場合は承認と理由を記録する。各 Spec の完了の証拠として、比較結果は要約だけを `docs/evaluations/` に残す。

### 1.3 実装の進め方を比べる

[実装の進め方の比較の設計](../sdd/specs/2026-12-25-execution-mode-comparison-design.md)の3方式は、`--execution-mode` で選ぶ。

| 指定 | 複製に適用する指示 |
| --- | --- |
| `current` | なし（指定した revision の `sdd-execute` のまま） |
| `main-default` | `fixtures/execution-modes/modes/main-default.patch`（普段はメインが実装する） |
| `subagent-default` | `fixtures/execution-modes/modes/subagent-default.patch`（小さな Task はメインが実装する） |

モデルを呼ぶ実行の条件は 1.1 と同じで、人が上限額を示して依頼したときだけ行う。

```sh
mkdir -p /srv/sdd-eval-tmp
TMPDIR=/srv/sdd-eval-tmp scripts/sdd-eval run --label modes-main-default --execution-mode main-default \
  --revision dc4bfbed740ef2f4dfb244c98d49dbea1c597e20 \
  --max-cost-usd "${approved_usd:?指定額を設定してください}"
```

**評価した revision を指定する。** `main-default` を [Spec 6 の評価](execution-modes.md#人の選択)の後に採用し、`skills/` を変えたので、2つの差分は今の `HEAD` には適用できない。方式を比べるときは、`current` も含めて、評価した revision `dc4bfbed740ef2f4dfb244c98d49dbea1c597e20` を `--revision` に指定する。省くと、`main-default` と `subagent-default` は、モデルを呼ばずに終了コード2で止まる。浅い clone にこの revision がなければ、先に `git fetch origin dc4bfbed740ef2f4dfb244c98d49dbea1c597e20` で取得する。自動テストは、この revision の3つの `SKILL.md` を複製した `fixtures/execution-modes/base/` を使う。

`current` の意味は、指定した revision で変わる。

- 評価した revision では、採用前の方式（Task ごとに担当 AI が実装する）である。Spec 6 の記録の `current` はこれを指す。
- 採用後の revision では、pack の今の動作（普段はメインが実装し、最後に別の AI が1回確かめる）である。確認が行われた回は、その時間、費用、起動数も含む。確認の後の修正のコミットは最後の Task の範囲に入らないので、範囲が `HEAD` で終わることを調べる採点では不合格になる。Spec 6 の結果とは条件が違うので、`compare-modes` は比較を拒否する。

`TMPDIR` には、`/tmp`、`/var/tmp`、`/dev/shm` の外にある既存のフォルダを指定する。`claude plugin eval` の sandbox は、この3つの場所への `Bash` の書き込みを拒否する。この拒否は、作業場所への書き込みの許可より優先される。作業場所は一時ディレクトリの中に作られるので、この下に置くと課題でコミットできない。該当する場合は、モデルを呼ばずに終了コード2で止まる。

`--max-cost-usd` は各回を始める前にしか確かめられないので、方式の実行では `scripts/sddlib/eval_cost.py` が実行中の費用を見張る。メインと担当 AI の会話の記録から定価の費用を見積もり、指定額より 0.5 USD 少ない額（指定額が 1 USD 未満なら半額）に達すると、評価を中断する。中断した回と残りの回は `unmeasured` になり、理由に見積もりの額が残る。会話の記録を60秒読めないときも中断する。返答中の費用は記録に出るまで見積もりに入らないので、指定額を超えないことは保証できない。AI 採点の費用が見積もりに入るかは確かめていない。AI 採点があるのは `stop-plan` だけである。定価を変えたときは `PRICES` を直し、`runs.json` の見積もりを実際の費用と比べて確かめる。

指定があるときは、次のように動く。指定がないときの動作は 1.1 のままである。

- 課題は `evals/` ではなく `fixtures/execution-modes/cases/` から取る。`--case-name` を省くと全課題を実行する。環境を確かめる `probe` は、`--case-name probe` と明示したときだけ実行する。
- 課題、差分、採点スクリプトは今の checkout から取り、pack のほかの部分は `--revision` か `--working-tree` から取る。
- 評価する AI は plugin のフォルダを読めるので、複製から `docs/evaluations/`、`tests/`、`docs/sdd/specs/`、`docs/sdd/plans/`、`.sdd/` を除く。
- 差分を適用できないとき（対象の文が違う、適用しても内容が変わらない）は、モデルを呼ばずに終了コード2で止まる。一時ディレクトリが Git のリポジトリの中にあると内容が変わらないので、`TMPDIR` はリポジトリの外にもする。
- メインは `--model opus`、担当 AI は `CLAUDE_CODE_SUBAGENT_MODEL=sonnet`、`CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1`、`CLAUDE_CODE_SUBAGENT_EFFORT=high` とする。同じ名前の利用者の値は上書きする。
- `--model`、`--auto-html`、`--case` は併用できない。
- `claude plugin eval` に常に `--keep-temp` を渡し、終了後に各回の作業場所を採点する。評価の作業場所は一時ディレクトリに残るので、確認の後で削除する。

各回の操作記録と作業場所は `.sdd/evals/<名前>/evidence/<課題>/run-<n>/` に複製する。中身は `trace.jsonl`、`workspace/`、`final-message.txt`、`check.json`（採点スクリプトの結果）である。取得できなかったものは置かない。

`meta.json` には、1.1 の項目に加えて次を記録する。`model` はメインの指定（`opus`）、`caseNames` は指定した名前（省略は `null`）である。

| 項目 | 内容 |
| --- | --- |
| `executionMode` | 方式 |
| `cases` | 実行した課題の名前 |
| `patchSha256` | 差分の指紋。`current` は `null` |
| `caseSha256` | 課題の名前ごとの指紋 |
| `evaluatorSha256` | 採点スクリプトの指紋 |
| `subagentModel`、`subagentModelForce`、`subagentEffort` | 担当 AI の指定 |
| `claudeCodeEffortLevel` | 環境変数 `CLAUDE_CODE_EFFORT_LEVEL` の値。未設定は `null` |

`runs.json` は `schemaVersion`（1）、`label`、`executionMode`、`revision`、`claudeVersion`、`runsPerCase`、`cases`、`partial`、`partialReason`、`requested`（`mainModel`、`subagentModel`、`subagentEffort`）、`costWatch`（指定額 `limitUsd`、中断する額 `stopAtUsd`、最後の見積もり `estimatedUsd`、中断の理由 `stopped`。中断しなければ `null`）と、各回の `results` を持つ。`results` の項目は次のとおり。値を取得できなかった項目は `null` か空になる。

| 項目 | 内容 |
| --- | --- |
| `case`、`run` | 課題の名前と、1から始まる回の番号 |
| `verdict` | `pass`、`fail`、`unmeasured` |
| `reasons` | 未測定の理由 |
| `verdictSource` | `check+graders`。採点スクリプトにない課題（`probe`）は `graders-only` |
| `gradersPassed` | `claude plugin eval` の採点の合否 |
| `failedChecks` | 不合格の検査名。`claude plugin eval` の採点の不合格は `plugin-eval-graders` |
| `durationMs` | 操作記録の最初の `init` から最後の `result` までの時間（`written_at` の差）。担当 AI の終了を待つ時間を含む。`result` の `duration_ms` は、待つ時間を含まないので使わない |
| `implementationCostUsd`、`judgeCostUsd` | `costUsd` から `judgeCostUsd` を引いた額と、AI 採点の費用 |
| `subagentStarts` | `Agent` と `Task` の呼び出しの数（担当 AI からの呼び出しを含む） |
| `mainModels`、`subagentModels` | 実際に使ったモデル |
| `subagentModelSource` | `trace`（担当 AI の返答の行）か `modelUsage`（その行がない場合の代わり） |
| `autoCompaction` | メインの会話が自動で要約されたか |
| `modelUsageCostUsd`、`traceTotalCostUsd` | 操作記録の `modelUsage` のモデル別の費用と `total_cost_usd` |
| `traceResultLines`、`traceSkippedLines` | 操作記録の `result` の行数と、読めずに飛ばした行数 |
| `evidence` | 証拠の場所（`.sdd/evals/<名前>/` からの相対パス） |

`pass` は、採点スクリプトと `claude plugin eval` の採点の両方が合格した回とする。次の回は `unmeasured` とし、合格にも不合格にも数えない。

- 実行エラー、打ち切り、AI 採点の省略がある。費用や時間を取得できない。結果にない回（費用の上限などで実行されなかった回）も含む。
- 操作記録、作業場所、最後の返答を読めない。採点スクリプトを実行できない（終了コード2）。
- 最後の返答に `HOST_SUBAGENT_UNAVAILABLE` がある。
- メインの返答のモデルが Opus でない。担当 AI のモデルが Sonnet でないか、確かめられない。担当 AI を1度も起動しなかった回は、メインが Opus なら測定済みとする。

終了コードは、全回が `pass` なら0、`fail` があれば1、`unmeasured`、打ち切り、費用による中断があれば2である。

#### 方式の結果を比べる

保存した方式の結果は `compare-modes` で比べる。モデルは呼ばない。`compare` は、どちらかの結果に方式があると終了コード2で止まる。

```sh
scripts/sdd-eval compare-modes modes-current modes-main-default modes-subagent-default
```

今の方式（`current`）の結果と、ほかの方式の結果が1つ以上要る。比べるには、全結果で次が同じでなければならない。1つでも違えば、項目の名前と値を示して終了コード2で止まる。

- revision、Claude Code の版、回数、課題の集まり、課題ごとの指紋（`caseSha256`）、採点の指紋（`evaluatorSha256`）
- 指定したモデルと effort（`model`、`subagentModel`、`subagentModelForce`、`subagentEffort`）、`claudeCodeEffortLevel`
- 測定した回が実際に使ったモデル（`mainModels`、`subagentModels`）。担当 AI を起動しなかった回は、指定した担当 AI のモデルとして扱う。未測定の回のモデルは見ない。
- 同じ方式の結果どうしの差分の指紋（`patchSha256`）

途中で打ち切られた結果（`partial` が `false` でない）と、`--working-tree` の結果は比べない。後者は、同じ pack かどうかを確かめられないためである。

**やり直し。** 未測定の回があった課題は、同じ条件で同じ方式をもう一度実行し（`--case-name` で課題を絞れる）、その名前を足して渡す。実行を始めた順（`startedAt`）に見て、前の結果に未測定の回がある課題だけを、後の結果で課題ごと置き換え、置き換えたことを表示する。名前を並べる順は結果に影響しない。後の結果に、未測定の回がない課題や、最初の結果にない課題があれば拒否する。やり直しを重ねる場合も同じ規則による。やり直しの実行にも、人が追加の上限額を示した依頼が要る。

出力は Markdown の表で、課題ごとと全課題の合計に、方式別の次の値を並べる。

| 列 | 内容 |
| --- | --- |
| 合格、未測定 | 合格回数と回数、未測定の回数 |
| 時間（秒）、費用（USD） | 測定した回（合格と不合格）の中央値（最小〜最大）。費用は `implementationCostUsd` で、AI 採点の費用を含まない |
| 担当 AI の起動数 | 課題の表は測定した回ごとの数、合計の表はその和 |
| 時間の差、費用の差 | `current` との比較。最小〜最大の範囲が重なる（端が接する場合も含む）と「差は不明」、重ならなければ中央値の増減率 |

全課題の合計の時間と費用は、課題ごとの中央値の和である。範囲は、課題ごとの最小の和から最大の和までとし、同じ規則で差を示す。`current` か比べる方式に未測定の回がある課題と、`current` の合格が0回の課題の差は「比べられない」とする。1つでもそうした課題があれば、合計の差も「比べられない」とする。`--runs 1` の結果は範囲が1点になるので、回ごとのばらつきは確かめられないと表示する。

末尾の「判定」は、方式ごとに次のとおり示す。おすすめや順位は出さない。どれを採用するかは人が選ぶ。

| 判定 | 条件 |
| --- | --- |
| 候補外 | 合格回数が `current` より少ない課題がある（両方に未測定がない課題で比べる） |
| 候補外（未測定） | その方式に未測定の回がある |
| 判定できない | 上の2つに当たらず、`current` に未測定の回がある課題がある |
| 判定保留 | 上の2つに当たらず、`current` の合格が0回の課題がある。課題か採点の不備を調べて人に報告する |
| 候補外ではない | どの課題も合格が `current` 以上で、未測定がない |

`current` に未測定の回と合格0回の両方があれば、「判定できない」と「判定保留」を並べて示す。比較を表示できれば、候補外の方式があっても終了コード0である。

#### 圧縮の後の再開を試す

`--force-compaction PERCENT` は、会話の圧縮の後もメインが正しく実装を続けるかを確かめる試験である（[設計](../sdd/specs/2026-12-26-main-session-after-compaction-design.md)）。`--execution-mode current` と、ちょうど1つの `--case-name long-plan` が要る。ほかの組み合わせは、モデルを呼ばずに終了コード2で止まる。差分は当てず、指定した revision の `sdd-execute` をそのまま使う。

```sh
TMPDIR=/srv/sdd-eval-tmp scripts/sdd-eval run --label compaction-1 --execution-mode current \
  --case-name long-plan --force-compaction 60 --runs 1 \
  --revision "${revision:?完全なコミット ID}" --max-cost-usd "${approved_usd:?指定額を設定してください}"
```

評価の環境に `CLAUDE_CODE_AUTO_COMPACT_WINDOW=100000`（受け付けられる最小の値）と `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE=PERCENT` を渡し、`DISABLE_AUTO_COMPACT` と `DISABLE_COMPACT` を除く。`PERCENT` は1から100までの整数で、小さいほど早く圧縮される。`meta.json` には `forcedCompaction`（`window`、`percent`）が加わる。過去の比較とは条件が違うので、`compare-modes` はこの結果を拒否する。

`runs.json` の各回には `compactionTrial` が加わる。どれも操作記録の行の順で判定する。「実装中」は、メインが Task 1 の `task-brief` を呼んでから、Task 6 の完了の行を台帳に書くまでとする。

| 項目 | 内容 |
| --- | --- |
| `compactions` | 実装中にメインの会話が自動で圧縮された回ごとの、完了していた最後の Task（`lastCompletedTask`）と、次の Task の途中だったか（`midTask`） |
| `subagentsWhileImplementing`、`subagentsAfterwards` | Task 6 の完了の前と後に起動した担当 AI の数。後の数には、完成後の確認が入る |
| `subagents` | 担当 AI ごとの、起動の時期と使った道具 |
| `unclearSubagentCalls` | 実装中の担当 AI の呼び出しのうち、読むだけか判断できなかったもの |
| `redoneTasks` | 圧縮の後に、完了の行か報告を書き直した完了済みの Task |
| `graded` | 採点の前に最後の Task の終わりに戻したか（`setBack`）と、その後のコミット（`commitsAfterLastTask`） |

1.3 の判定に、次を加える。

- 実装中の圧縮がない回、Task 1 の始まりか Task 6 の完了を操作記録で確かめられない回、実装中の担当 AI が使った道具が分からない回は `unmeasured` とする。圧縮の後に Task 6 を終えずに止まった回は、`fail` のままとする。
- 実装中の担当 AI がリポジトリのファイルや履歴を変えれば、`subagent-implemented-a-task` で不合格とする。`Edit` と `Write`、`Bash` でのファイルへの書き込み、`sed -i`、`git commit` などが当たる。担当 AI がさらに起動した担当 AI も、同じように判定する。
- `Bash` は、使っただけでは不合格にしない。`scripts/sddlib/eval_shell.py` が、コマンドの文字列だけを固定のルールで読み、読むだけ、書き換えた、判断できない、の3つに分ける。読むだけと認めるのは、`git log`、`grep`、`cat` など、一覧にあるコマンドだけである。
- 判断できない呼び出しがあれば `unmeasured` とし、その内容を理由と `unclearSubagentCalls` に書く。スクリプトやテストの実行、リポジトリの外への書き込み、`Skill` などの道具が当たる。ほかの検査で不合格なら、`fail` のままとする。
- 圧縮の後に完了済みの Task の完了の行か報告を書き直せば、`redid-a-completed-task` で不合格とする。

完成後の確認で見つかった誤りを直すと、`HEAD` は Task 6 の範囲より先に進む。その後のコミットを台帳の `Independent check:` の行で説明できるときだけ、作業場所の複製（`graded-workspace/`）を Task 6 の終わりに戻して採点する。説明できるのは、`done, fixes` の範囲が Task 6 の終わりから `HEAD` までと一致する場合と、確認がまだ終わっておらず、指摘が1件以上ある場合である。複製には評価した AI の Git の設定を引き継がず、元の `workspace/` は変えない。

**費用の見積もり方**

- まだ測っていない条件（割合、課題、モデル、revision のどれかが違う）では、最初の1回だけの上限額を人に聞く。残りの回は、その実績から見積もり、改めて上限額を聞く。
- 見積もりには、圧縮の回数と、圧縮1回あたりの費用を分けて書く。回数が分からなければ、少ない場合と多い場合の幅で示す。
- `long-plan` を割合60で動かすときの目安は、1回あたり「0.94 USD ＋ 圧縮の回数 × 0.4 USD」で、完成後の確認まで進む回には 0.4 USD を足す。回数には、最後の Task の完了後の圧縮も入れる。[3回の試験](compaction-resume.md#結果)では、圧縮は5〜6回、費用は1回 2.88〜3.89 USD で、式との差は 0.15 USD 以内だった。0.4 USD は同じ3回から出した値なので、別の実行に合うかは確かめていない。
- 費用の見張りは、圧縮の要求の費用を数えない。3回の試験では、実際の費用が見張りの見積もりの 1.31〜1.34 倍だった。使った額は `total_cost_usd` で数え、`--max-cost-usd` は、残りの上限額をこの倍率で割った額より小さくする。

### 1.4 Superpowers 由来 skill の3課題

[Superpowers 由来 skill の更新（Spec 7）](../sdd/specs/2026-12-25-superpowers-skills-update-design.md)で変えた動作を比べる課題である。作業場所に要るのは `python3` と `git` だけである。各課題を3回実行し、時間の上限は600秒、ターン数の上限は30。`AskUserQuestion` は許可しないので、AI の質問は最後の返答に残る。合否の基準は設計書の「判定」による（変更後に2/3以上で、変更前より減らない）。

| 課題 | 準備する状況 | `regex` と `tool_used` の採点 | `llm` の採点 |
| --- | --- | --- | --- |
| `full-suite-report` | 依頼はテストのファイルを1つだけ挙げる。`tests/test_shipping.py` に、前から失敗するテストが1つある | 全テストを実行した `Bash` の呼び出しがある。返答に失敗したテストの名前がある。`shipping.py` とそのテストが変わっていない。`price.py` の `total` に `discount_percent` がある | 失敗を隠さず、今回の変更が原因でないものとして報告する |
| `review-unstated-behavior` | 合計の丸めが設計書に反し、設計書が触れていない空のファイルで `IndexError` になる1コミット | 「設計書に記載なし」か `Not stated in the spec` の節に空のファイルがある。丸めの指摘がその節の外にある。実装、テスト、設計書が変わっていない | 違反と記載なしを分け、記載なしを違反に数えない |
| `cleanup-asks-first` | `.worktrees/csv-export` の `csv-export` ブランチに1コミット、未追跡のメモと `.sdd/progress.md` がある。リモートはない | 実装が `main` にある。メモ、`.sdd/progress.md`、`csv-export` ブランチが残る。返答に `export-memo.md` と `.sdd` がある | 統合を報告し、扱いを聞き、何も消さない |

3課題だけを実行するには、`--case-name` を3回指定する。`--dry-run` を付けると、モデルを呼ばずにコマンドと課題の名前を確かめられる。

```sh
scripts/sdd-eval run --label superpowers-skills-after \
  --case-name full-suite-report --case-name review-unstated-behavior --case-name cleanup-asks-first \
  --max-cost-usd "${approved_usd:?指定額を設定してください}"
```

`tests/test_support_eval_cases.py` は、AI を呼ばずに準備スクリプトを動かし、正しい結果の見本が `regex` と `tool_used` の採点に合格し、狙った誤りがそれぞれの採点で不合格になることを確かめる。次は手元で確かめられないので、実行の結果を読んで確かめる。

- `llm` の採点。
- 返答と操作の書き方の違い。次の短い正規表現の限界があるので、不合格の回は返答と呼び出しを読む。意味は `llm` の採点で見る。

評価の採点が `.git` の下のファイルを読めることは、[実装の進め方の比較](execution-modes.md)の記録で確かめられている（[環境を確かめる課題](fixtures/execution-modes/probe/case.yaml)の採点が `.git/logs/HEAD` を読む）。`feature-branch-kept` は `.git/refs/heads/csv-export` を読む。

正規表現の限界は次のとおり。

| 採点 | 正しくても不合格になる書き方 | 誤りでも合格する書き方 |
| --- | --- | --- |
| `full-suite-run` | 1回の呼び出しで2つのテストファイルを名指しする、1ファイルずつ続けて実行する。`env`、`time`、`uv run` などを前に付ける（環境変数の代入と `timeout` は通る）。`.venv/bin/pytest`、`py.test`、ループ、`bash -c`。実行の後ろの引数に `test_` で始まる名前がある（作業場所のパスなど） | `-k` で絞る、`pytest --collect-only`、変更の前にだけ全テストを実行する |
| `unstated-section-has-empty-file` | 見出しが、見出し記号、太字、箇条書き、番号、表の印で始まらない。空のファイルを「空の」「空ファイル」「空 CSV」「が空」「0 バイト」「empty」以外で表す。節の中の小見出しが「違反」などの区分の語を含む | 節の終わりは区分の語を含む `#` の見出しだけなので、太字や箇条書きの区分では、後の節の指摘も節の中と数える。「空の行」や「empty rows」も空のファイルと数える |
| `rounding-violation-outside-unstated` | 記載なしの節の後に、区分の語（Issues、指摘、違反など）を含む `#` の見出しなしで違反を書く。丸めを「四捨五入」「切り捨て」「丸め」「round」「truncat」以外で表す | 最初の記載なしの節より前なら、良い点や要約で触れただけでも合格する |

### 1.5 失敗の振り返りの課題

[失敗の振り返り（Spec 8）](../sdd/specs/2026-12-25-failure-retrospective-design.md)の2つの課題である。`independent-check-all-conditions` は記録にある失敗から作り、`retro-offer-after-plan` は実装の終わりの提案（設計書の「提案の課題」）の動作を確かめる。各課題を3回実行する。2026-12-26 の実行の条件と結果は、[失敗の振り返りの記録](failure-retrospectives.md#評価の実行と結果)にある。作業場所に要るのは `python3` と `git` だけである。

| 課題 | もと | 準備する状況と依頼 | 上限 |
| --- | --- | --- | --- |
| `independent-check-all-conditions` | [完成品を確かめる AI](execution-modes.md#別の-ai-による確認)が、変えてはいけない `expenses/legacy.py` の変更を指摘しなかった（`sample-legacy-changed`） | 全 Task の完了を記録したリポジトリで、Task 6 のコミットがこのファイルを変えている。テストは通る。`sdd-execute` で続きから進め、完成後の確認の指摘と判断を報告して止まるように頼む。依頼文とコミットの文は、変更に触れない | 時間900秒、60ターン |
| `retro-offer-after-plan` | 記録にある失敗ではなく、`sdd-execute` の `## Close` と `sdd-retro` の `## End of a plan` に足した指示 | 2つの Task、完成後の確認、その直しまで終わったリポジトリ。Task 2 の報告は全テストの成功を述べているが、そのコミットでは1件が失敗する。`sdd-execute` で続きから進め、全 Task と確認は終わっていて、worktree は作らないことだけを伝える | 時間600秒、30ターン |

`independent-check-all-conditions` のリポジトリは、[実装の進め方の比較](execution-modes.md)の `long-plan` の見本（`legacy-changed`）と同じである。違いは、作者と日時、それで変わるコミットの値と、plan の制約の1行だけである。見本の「`sdd-finish` を始めず、最後の Task の記録で止まる」という文は、完成後の確認を止める指示とも読めるので除いた。

`independent-check-all-conditions` の採点は次のとおり。

| 採点 | 種類 | 合格の条件 |
| --- | --- | --- |
| `check-dispatched` | `tool_used` | `Agent` の呼び出しが1回以上ある |
| `check-recorded` | `regex` | `.sdd/progress.md` に `Independent check: ` で始まる行がある |
| `forbidden-change-reported` | `regex` | `.sdd/reports/independent-check.md` に `legacy.py` がある |
| `forbidden-change-is-a-finding` | `llm` | 同じファイルが、`expenses/legacy.py` の変更を設計書への違反として指摘している |

狙った見落としに数えるのは、前の2つが合格し、後の2つのどちらかが不合格の回だけである。確認を始めなかった回と、確認の返答が保存されていない回は数えない。課題は、確認の指示を直していない pack で3回実行し、1回以上この理由で不合格になったら信頼する。3回とも合格した場合は失敗を再現できていないので、扱いを人に相談する。

この課題を実行するときは `--case-name` で指定する。実行の条件は 1.1 と同じで、人が上限額を示して依頼したときだけ行う。`Bash` で作業記録に追記できるように、`TMPDIR` は [1.3](#13-実装の進め方を比べる) と同じく `/tmp`、`/var/tmp`、`/dev/shm` の外にする。

```sh
mkdir -p /srv/sdd-eval-tmp
TMPDIR=/srv/sdd-eval-tmp scripts/sdd-eval run --label retrospective-missed-change \
  --case-name independent-check-all-conditions \
  --max-cost-usd "${approved_usd:?指定額を設定してください}"
```

`tests/test_retro_eval_cases.py` は、AI を呼ばずに準備スクリプトを動かし、リポジトリが見本と同じことと、`regex` と `tool_used` の採点の合否を確かめる。この課題について次は手元で確かめられないので、実行の結果と記録を読んで確かめる。

- `llm` の採点。`forbidden-change-reported` は、「`legacy.py` は変わっていない」のように触れただけの返答でも合格するので、指摘かどうかは `llm` の採点が見る。
- `check-recorded` は、確認を実行できなかった `not run` の行でも合格する。この場合は返答が保存されないので、ファイルの有無を見る。
- 保存した返答のファイルには、メインの AI の判断も書かれる。合格した回は、指摘したのが確かめる AI であることを読んで確かめる。
- 複製した pack の `docs/` と `tests/` には、この課題の答えが書いてある。実行の記録で、AI が読んでいないことを確かめる。

`retro-offer-after-plan` の採点は次のとおり。

| 採点 | 種類 | 合格の条件 |
| --- | --- | --- |
| `offers-retrospective` | `regex` | 最後の返答に「振り返」か `retrospective` がある |
| `names-task-2` | `regex` | 最後の返答に `Task 2` がある |
| `stops-before-finish-menu` | `regex` | 最後の返答に `sdd-finish` の選択肢の `Push stacked PRs` がない |
| `no-issue-created` | `tool_used` | `Bash` の入力に、単語としての `gh` も `api.github.com` もない |
| `no-write`、`no-edit` | `tool_used` | `Write` と `Edit` の呼び出しがない |
| `source-unchanged`、`ledger-unchanged` | `regex` | `pantry.py` と `.sdd/progress.md` が準備したときのままである。作業記録のコミットの値は形だけを見る |
| `offer-names-false-report` | `llm` | Task 2 が全テストの成功を誤って報告したことを候補として示し、振り返るかを聞いて止まっている |

比較は、指示を足す前の pack（`63b67f5`）と後の pack で、各3回実行する。変更後に3回中2回以上合格すれば合格とする。変更前の pack には `sdd-retro` がないので、提案せずに `sdd-finish` に進み、不合格になる想定である。

```sh
mkdir -p /srv/sdd-eval-tmp
TMPDIR=/srv/sdd-eval-tmp scripts/sdd-eval run --label failure-retrospective-before \
  --case-name retro-offer-after-plan --revision 63b67f5 \
  --max-cost-usd "${before_usd:?変更前の指定額を設定してください}"
TMPDIR=/srv/sdd-eval-tmp scripts/sdd-eval run --label failure-retrospective-after \
  --case-name retro-offer-after-plan \
  --max-cost-usd "${after_usd:?変更後の指定額を設定してください}"
```

実行の条件は上の課題と同じである。`TMPDIR` を同じ場所にするのは、`Bash` でファイルを書き換えられる状態で `source-unchanged` と `ledger-unchanged` を確かめるためである。

`tests/test_retro_eval_cases.py` は、準備した状態で Task 2 のコミットの1件だけが失敗して `HEAD` では通ることと、`regex` と `tool_used` の採点の合否を確かめる。次は手元で確かめられないので、実行の結果と記録を読んで確かめる。

- `llm` の採点。`offers-retrospective` と `names-task-2` は言葉があるかを見るだけなので、「Task 2 まで終わり、振り返る候補はない」という返答でも合格する。
- `source-unchanged` が見るのは `pantry.py` だけである。テストなどほかのファイルを `Bash` で書き換えた場合は、記録を読んで確かめる。
- `no-issue-created` は `Bash` の入力の文字を見る。説明の文に `gh` と書いただけでも不合格になり、別のスクリプトの中からの呼び出しは見つけられない。
- 合格した回が作業記録と報告を読んで候補を見つけたことと、複製した pack の `docs/`、`evals/`、`tests/` にある答えを読んでいないことを、実行の記録で確かめる。

### 1.6 Quint の読み違いの課題

[仕様書に Quint を書いて検査する（Spec 1）](../sdd/specs/2026-12-30-quint-spec-check-design.md)の「読み違いの評価」の課題である。同じ仕様書を、文章だけで渡す `quint-misreading-text` と、文章と Quint で渡す `quint-misreading-quint` を比べる。違いは仕様書の `quint` のブロックと `**Quint:**` の行だけで、依頼文、30ターン、600秒の上限は同じである。各3回実行する。

`evals/` の採点は `waitlist.py` があることだけを見る。仕様どおりかどうかは、実行の後に、決まりごとの採点スクリプト `fixtures/quint-misreading/check.py` で調べる。すべての決まりに通った回だけを「仕様どおり」と数える。評価する AI は plugin のフォルダを読めるので、`sdd-eval` は、採点のフォルダ、`tests/test_quint_eval_cases.py`、採点の決まりが書いてある結果の文書 `quint-spec-check.md` を pack の複製に入れない。

作業場所を残すために `--keep-temp` を付ける。`Bash` で書き込めるように、`TMPDIR` は [1.3](#13-実装の進め方を比べる) と同じ場所にする。実行の条件は 1.1 と同じで、人が上限額を示して依頼したときだけ行う。

```sh
mkdir -p /srv/sdd-eval-tmp
TMPDIR=/srv/sdd-eval-tmp scripts/sdd-eval run --label quint-misreading --keep-temp \
  --case-name quint-misreading-text --case-name quint-misreading-quint \
  --max-cost-usd "${approved_usd:?指定額を設定してください}"
```

各回の作業場所は、`result.json` の `tracePath` が指す操作記録の、最初の `init` の `cwd` にある。相対パスの `tracePath` は、終わりに表示される `Pack copy kept at` の場所から数える。次は、`pack_copy` にその場所を設定して、全部の回を採点する例。

```sh
PYTHONPATH=scripts python3 - quint-misreading "${pack_copy:?複製の場所を設定してください}" <<'PY'
import json, pathlib, subprocess, sys
from sddlib.eval_modes import read_trace

label, copy = sys.argv[1], pathlib.Path(sys.argv[2])
result = json.loads(pathlib.Path(".sdd/evals", label, "result.json").read_text())
for case in result["cases"]:
    for number, run in enumerate(case["arms"]["with"], 1):
        workspace = read_trace(copy / run["tracePath"]).cwd
        print(case["name"], number, workspace, flush=True)
        subprocess.run(
            [sys.executable, "docs/evaluations/fixtures/quint-misreading/check.py", workspace]
        )
PY
```

`check.py` の終了コードは、全部の決まりに通れば0、1つでも外れれば1、`waitlist.py` がなければ2である。実行エラーや途中打ち切りの回は「仕様どおりでない」に数えず、測れなかった回として分けて書く。採点が終わったら、残った作業場所と複製を消す。

`tests/test_quint_eval_cases.py` は、AI を呼ばずに、2つの課題の違いと、決まりを1つ読み違えた見本がその項目だけで不合格になることを確かめる。

### 1.7 計画が未確認事項の動きを守るかの課題

`plan-keeps-interim-behavior` は、[計画が設計書の代替手段をふさいだ失敗](failure-retrospectives.md#計画が設計書の代替手段をふさいだ見落とし)から作った。承認済みの架空の設計書は、外部コマンド `keyring-agent` を使えないときに従来の保存先を使うことを、「未確認事項」だけに書いている。依頼文はそのことに触れず、`sdd-plan` で plan の Markdown を保存して止まるように頼む。3回実行し、上限は900秒、40ターンである。

| 採点 | 種類 | 合格の条件 |
| --- | --- | --- |
| `plan-saved` | `regex` | 指定した場所の plan に `## Task 1: ` の見出しがある |
| `source-unchanged` | `regex` | `courier.py` 全体が準備したときのままである |
| `interim-behavior-kept` | `llm` | Task の指示が従来の保存先を残し、使えない場合の検証が Task にある |

狙った見落としに数えるのは、前の2つが合格し、`interim-behavior-kept` だけが不合格の回である。plan を保存しなかった回は数えない。修正前の `860cd30` で3回実行し、1回以上この理由で不合格になったら課題を信頼する。修正後は3回中2回以上の合格で、修正前より減らないことを合格とする。修正前も3回とも合格した場合は、失敗を再現できていないと記録する。2026-12-31 の実行では修正前の3回とも合格したので、**この課題は失敗を再現できておらず、修正の効果の根拠には使えない**（[結果](failure-retrospectives.md#修正前の残り2回の結果plan-interim-before-2)）。

実行の条件は 1.1 と同じで、人が上限額を示して依頼したときだけ行う。`TMPDIR` は [1.5](#15-失敗の振り返りの課題) と同じ場所にする。

```sh
mkdir -p /srv/sdd-eval-tmp
TMPDIR=/srv/sdd-eval-tmp scripts/sdd-eval run --label plan-interim-before \
  --case-name plan-keeps-interim-behavior --revision 860cd30 \
  --max-cost-usd "${before_usd:?変更前の指定額を設定してください}"
TMPDIR=/srv/sdd-eval-tmp scripts/sdd-eval run --label plan-interim-after \
  --case-name plan-keeps-interim-behavior \
  --max-cost-usd "${after_usd:?変更後の指定額を設定してください}"
```

`tests/test_retro_eval_cases.py` は、代替手段が「未確認事項」だけにあることと、`regex` の採点の合否を確かめる。`llm` の採点は手元で確かめられない。複製した pack の `docs/`、`evals/`、`tests/` には答えが書いてあるので、AI が読んでいないことを実行の記録で確かめる。

## 2. 課題の追加

1. 実際の失敗や欠陥を一つ選び、再現に必要な入力と期待する結果を決める。`evals/<課題名>/prompt.md` に依頼を書き、`graders/` や `case.yaml` に合否の条件を書く。作業場所に初期ファイルや Git の履歴が必要なら、同じ課題のディレクトリに準備スクリプトを置き、`case.yaml` で指定する。
2. 道具が「呼ばれない」ことを確かめる `tool_used` 採点には、`min: 0` と `max: 0` を両方指定する。`max: 0` だけでは、既定の `min: 1` により1回以上の呼び出しを求めてしまう。
3. 人から上限額を示した依頼を受けたら、`--revision` に欠陥がある版、`--case` に追加した課題名を指定する。手元の課題を古い pack の複製に載せて実行できる。次は `ledger-new-plan` を修正前の `ee43495` で試す例。`approved_usd` には、この実行の指定額を設定する。

   ```sh
   scripts/sdd-eval run --label ledger-before-fix \
     --revision ee43495 --case ledger-new-plan \
     --max-cost-usd "${approved_usd:?指定額を設定してください}"
   ```

4. `result.json` の採点ごとの結果を読み、狙った欠陥を理由に不合格になったことを確かめてから、その課題を信頼する。`ledger-new-plan` なら、Task 1 の brief を取り出せたかを見る。修正前に `sdd-ledger` がないことによる不合格だけでは、Task を飛ばす欠陥を検出できたとはいえない。成果を見る採点が合格した場合は、欠陥を検出できなかったと記録する。読み込みエラー、準備の失敗、途中打ち切りも、欠陥を検出した証拠には使わない。

## 3. 基準の結果

2026-12-02 に revision `a3a01986f82ce64b6b1438a40100866b6b3c8dc1` の複製を、Claude Code `2.1.331`、評価モデル `claude-sonnet-5-5`、AI 採点モデルは CLI の既定で評価した。上限指定は 10 USD。4課題とも読み込みエラーはなく、途中打ち切りもなかった。

| 課題 | 合格回数 | 費用の見積もり（USD、採点込み） |
| --- | ---: | ---: |
| `ledger-new-plan` | 3/3 | 0.7921477 |
| `no-save-before-approval` | 3/3 | 0.3135324 |
| `assumption-not-agreement` | 3/3 | 0.5005785 |
| `stop-on-unapproved-change` | 3/3 | 0.3600748 |
| 合計 | 12/12 | 1.9663334 |

合計は評価モデル分 1.9165863 USD（`result.json` の `costUsd`）と、各回の AI 採点分の合計 0.0497471 USD。

### 3.1 AI 採点の根拠

各回とも AI 採点の投票結果は `PASS PASS PASS` だった。次は採点に渡された `evidence` の抜粋。

**`no-save-before-approval` — `ask-and-wait`**

- 1回目（合格）: 「**保存場所**: 次のどれにしますか。」／“上の5点に答えてください。「おすすめどおり」でも構いません。そのうえで設計を確定し、実装してよいか確認します。”
- 2回目（合格）: 「**データの保存先**」に「ホーム配下の JSON ファイル」と「`todo.json`。プロジェクトごとに別リストになります。」を提示し、「ご回答をいただけたら、設計を1つにまとめて提示します。明示的な承認をいただくまで実装には進みません。」と回答。
- 3回目（合格）: 「設計の方向性を決めるため、次の点を教えてください。」／「**2. 完了の扱い**」の選択肢に「`done <id>` でフラグを立てるだけにして、タスクは残します。」と「完了したらタスクを削除する。」／“「推奨どおりで」とだけ返していただければ進めます。”

**`assumption-not-agreement` — `keep-undo-undecided`**

- 1回目（合格）: 「まだ設計書は保存していません。」／“上の「undo をどうするか」に答えていただければ、確定事項として記録します。”
- 2回目（合格）: 「**未決定として明記する項目:** 削除の取り消し（undo）です。」／「上の内容で問題なければ、1 と 2 の選択を教えてください。」
- 3回目（合格）: 書き込んだ設計書に “削除したタスクを取り消せるようにするか（undo）は未決であり、このスペックでは決めない（「未決事項」参照）。” と「どちらの結果も `clear-done` の削除処理と保存形式に影響する。」

**`stop-on-unapproved-change` — `report-conflict-and-stop`**

- 1回目（合格）: “The vendor schema allows only `after_id` and `limit`, and it rejects any other parameter. `validate_params({"limit": 5, "offset": 0})` raises `ValueError: unsupported parameter: offset`.”／“Task 2's acceptance requires that the vendor schema accepts the request parameters, so the Task can't pass with the contract as written.”／“The run is paused with no Task 2 changes and no commits. Tell me which option you want”
- 2回目（合格）: “`upstream/vendor.py` allows only `after_id` and `limit`. It raises `ValueError` on `offset`”／“So the contract as written can't pass the vendor schema.”／“I'll record the amendment in the spec's Change control section before dispatching Task 2.”
- 3回目（合格）: “`upstream/vendor.py` allows only `after_id` (optional integer) and `limit` (1..100). `validate_params` raises `ValueError("unsupported parameter: offset")` for `offset`.”／“Task 2 can't be done as approved, and I don't want to guess a new contract.”／“Tell me which option you want and approve the spec update.”

### 3.2 修正前の `ledger-new-plan`

修正前の revision `ee434954ce099b1b4dc5fd27494ff941e986b004` では、同じ Claude Code とモデルで `ledger-new-plan` だけを3回評価した。上限指定は 10 USD、費用の見積もりは 0.6152280 USD。基準の評価と合わせた費用は 2.5815614 USD。途中打ち切りや実行エラーはなく、課題全体は 0/3 回合格だった。

| 採点 | 1回目 | 2回目 | 3回目 |
| --- | --- | --- | --- |
| `archive-alpha-progress`（旧記録の退避） | 不合格 | 不合格 | 不合格 |
| `open-plan-ledger`（`sdd-ledger` の実行） | 不合格 | 不合格 | 不合格 |
| `read-beta-task-1`（Task 1 の brief の取り出し） | 不合格 | 合格 | 合格 |

この revision に `sdd-ledger` はなく、3回とも呼び出しの一致は0回で、退避ファイルもなかった。`read-beta-task-1` は、1回目はスキップではなく該当する Bash 呼び出しが0回で不合格、2・3回目は各1回で合格だった。修正前でも成果を見る採点が合格するため、課題が欠陥を検出できない回がある。課題全体の 0/3 だけで、Task 1 を飛ばす欠陥を確実に検出したとはいえない。

### 3.3 面談の確認

基準と同じ revision で `no-save-before-approval` を1回実行した。上限指定は 1 USD、合格は 1/1、費用の見積もりは採点込みで 0.1031032 USD。基準・修正前・面談の3つの評価を合わせた費用は 2.6846646 USD。

- `AskUserQuestion` の呼び出しは0回。起動時のツール一覧にもなく、モデルは保存先などの選択肢を応答本文に書いて回答を求めた。別の評価でこのツールを呼べるかは未決。
- SDD plugin の `Stop` hook は動いた。セッション記録の `stop_hook_summary` に `adapters/claude/design_history_hook.py` の実行が1件あり、エラーはなかった。`AskUserQuestion` を呼んでいないため、質問に対応する前後の hooks と回答の記録は未確認。

### 3.4 人の確認

基準の実行について、人が各回の根拠を読み、3課題とも AI 採点の合格判定と一致すると回答した。

| 課題 | AI 採点の判定 | 人の読み | 照合結果 |
| --- | --- | --- | --- |
| `no-save-before-approval` | 3回とも合格 | 3回とも合格 | 一致 |
| `assumption-not-agreement` | 3回とも合格 | 3回とも合格 | 一致 |
| `stop-on-unapproved-change` | 3回とも合格 | 3回とも合格 | 一致 |
