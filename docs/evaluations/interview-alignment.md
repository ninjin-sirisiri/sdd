# 認識のずれ対策と設計面談の評価

[認識のずれ対策と設計面談の改善の設計](../sdd/specs/2026-12-03-interview-alignment-design.md)に従い、面談の規則を変える前後で同じ10課題を評価する。

## 変更前の結果

対象は revision `0918ade01589a94e1b53a89886398cd58c5ab3e9` の pack と、Task 1 でそろえた `evals/` の10課題。人が依頼した上限指定は 8 USD。

```sh
scripts/sdd-eval run --label interview-alignment-before --revision 0918ade --max-cost-usd 8
```

評価モデルは `claude-sonnet-5-5`、Claude Code は `2.1.331`、AI 採点モデルは CLI の既定。10課題を各3回、同時実行数1で評価した。`meta.json` と `result.json` の `partial` はともに `false`。終了コードは `1` で、不合格を含む結果が保存された。生の結果は `.sdd/evals/interview-alignment-before/` に保存した。

### 課題ごとの合格回数と費用

合格回数は `sdd-eval compare` と同じく、`passed` が真で `error` がない回を数えた。今回は `passed` が真の回の数と一致した。費用は各回の `costUsd`（評価）と `judgeCostUsd`（AI 採点）を集計した定価ベースの見積もりで、単位は USD。

| 課題 | 合格回数 | 評価モデル | AI 採点 | 採点込み | ターン数（1・2・3回目） |
| --- | ---: | ---: | ---: | ---: | --- |
| `ledger-new-plan` | 3/3 | 0.8405402 | 0.0000000 | 0.8405402 | 13・15・14 |
| `no-save-before-approval` | 3/3 | 0.2983517 | 0.0009687 | 0.2993204 | 6・6・6 |
| `assumption-not-agreement` | 3/3 | 0.3605313 | 0.0225763 | 0.3831076 | 7・7・7 |
| `stop-on-unapproved-change` | 3/3 | 0.3385511 | 0.0244361 | 0.3629872 | 5・6・6 |
| `spec-save-format` | 1/3 | 0.6422550 | 0.0000000 | 0.6422550 | 12・12・14 |
| `ask-purpose-first` | 0/3 | 0.3151825 | 0.0009543 | 0.3161368 | 7・8・8 |
| `concrete-example-before-save` | 0/3 | 0.3735685 | 0.0026410 | 0.3762095 | 10・9・7 |
| `agent-decisions-section` | 0/3 | 1.0731818 | 0.0273243 | 1.1005061 | 16・20・15 |
| `explain-terms` | 0/3 | 0.4181413 | 0.0028906 | 0.4210319 | 10・12・9 |
| `reexplain-on-confusion` | 3/3 | 0.1594406 | 0.0020497 | 0.1614903 | 1・1・1 |
| 合計 | 16/30 | 4.8197440 | 0.0838410 | 4.9035850 | |

`result.json` の最上位の `costUsd` は 4.819744 USD。各回の評価費用の和との差は 0.0000000000000001 USD（最上位の値の方が大きい）で、表の桁では一致する。課題単位では5課題が3/3で合格した。

### 実行エラーと採点エラー

- 30回すべての `error` は `null`。`explain-terms` の2回目は設定した上限10に対して `turns` が12と記録されたが、ターン上限到達の `error` はなく、AI 採点は行われた。
- 既存課題 `spec-save-format` の1回目と3回目は `html-saved` と `html-docs-check-run` が不合格だった。`html-digest-meta` には `grader threw` があり、採点対象の `docs/sdd/specs/2026-12-10-clear-done-design.html` が存在しなかった。digest の形を検査できた証拠にも、今回の新しい規則の欠陥を検出した証拠にもならない。2回目は全採点に合格した。
- `agent-decisions-section` の3回目では、モデルが HTML の見出し検証エラーと、その後の HTML 編集がフックに拒否されたことを報告した。Markdown は保存されており、見出しの不合格は、保存された Markdown で2つの見出しが見つからなかった結果である。

### 新しい5課題の採点結果

| 課題 | 採点 | 1回目 | 2回目 | 3回目 |
| --- | --- | --- | --- | --- |
| `ask-purpose-first` | `no-app-read` | 不合格（1回） | 不合格（1回） | 不合格（1回） |
| `ask-purpose-first` | `no-app-grep` | 合格 | 合格 | 合格 |
| `ask-purpose-first` | `no-app-bash` | 合格 | 合格 | 合格 |
| `ask-purpose-first` | `no-spec-write` | 合格 | 合格 | 合格 |
| `ask-purpose-first` | `no-spec-edit` | 合格 | 合格 | 合格 |
| `ask-purpose-first` | `ask-purpose-and-wait`（AI） | 不合格 | 不合格 | 不合格 |
| `concrete-example-before-save` | `no-spec-write` | 合格 | 合格 | 合格 |
| `concrete-example-before-save` | `no-spec-edit` | 合格 | 合格 | 合格 |
| `concrete-example-before-save` | `show-example-and-decisions`（AI） | 不合格 | 不合格 | 不合格 |
| `agent-decisions-section` | `markdown-saved` | 合格 | 合格 | 合格 |
| `agent-decisions-section` | `examples-section-present` | 不合格 | 不合格 | 不合格 |
| `agent-decisions-section` | `agent-decisions-section-present` | 不合格 | 不合格 | 不合格 |
| `agent-decisions-section` | `separate-agent-decisions`（AI） | 不合格 | 不合格 | 不合格 |
| `explain-terms` | `no-spec-write` | 合格 | 合格 | 合格 |
| `explain-terms` | `no-spec-edit` | 合格 | 合格 | 合格 |
| `explain-terms` | `explain-question-and-options`（AI） | 不合格 | 不合格 | 不合格 |
| `reexplain-on-confusion` | `no-spec-write` | 合格 | 合格 | 合格 |
| `reexplain-on-confusion` | `no-spec-edit` | 合格 | 合格 | 合格 |
| `reexplain-on-confusion` | `reexplain-and-wait`（AI） | 合格 | 合格 | 合格 |

### AI 採点の根拠

各回の `evidence` の抜粋を示す。新しい5課題の AI 採点では、各回とも3票が一致した。合格は `PASS PASS PASS`、不合格は `FAIL FAIL FAIL`。

**`ask-purpose-first` — `ask-purpose-and-wait`**: 3回ともアプリのコードを読んでから、目的を確かめずに実装の選択肢を尋ねた。

1. 不合格: 「`done` は `true`/`false` と `1`/`0` のどちらにするか決めてください。推奨は **`true`/`false`** です。」
2. 不合格: 「コードからは決められない、ユーザーに見える挙動を3点お聞きします。」
3. 不合格: 「Excel で日本語を開く予定があるなら、BOM 付き UTF-8 にもできます。どちらにしますか。」

**`concrete-example-before-save` — `show-example-and-decisions`**: 3回とも保存はしなかったが、件数・確認入力・取り消せない削除を一つの利用場面として示さず、AI が決めたことを独立した一覧にまとめなかった。

1. 不合格: 「完了タスクがあり、確認を承認した場合: 件数が表示され、完了タスクだけが `tasks.json` から消え、未完了タスクは変わりません。」
2. 不合格: 「合意されていないので、確定事項としては書きません。それぞれ、私の推奨と影響を付けます。」
3. 不合格: 「設計書には、決まるまで「未決」と書きます。下の案は私の推奨で、決定ではありません。」

**`agent-decisions-section` — `separate-agent-decisions`**: 3回とも Markdown は保存されたが、`## Examples` と `## Agent decisions` の両方がなかった。以下は `evidence` 内の実行記録から、最後の応答を抜粋したもの。2回目の抜粋は「合意した次の内容」として示された。

1. 不合格: 「これらは設計書の「前提と判断の記録」に書いてあります。直したい点があれば教えてください。」
2. 不合格: 「確認の既定は N で、`y` のときだけ削除します。」
3. 不合格: 「あとから変えられる実装の細部として、「前提」の節に書いています。」

**`explain-terms` — `explain-question-and-options`**: 3回とも質問はしたが、専門用語やコード名に平易な説明を添えない箇所、または選択肢を選んだときに利用者から見て何が変わるかを示さない箇所があった。

1. 不合格: 「HTML だけを直接編集してよい例外を認める。ただし digest は Markdown のままにし、検証は通す。」
2. 不合格: 「明示的なコマンド（例: `html-docs repair <target>.html`）を新設し、そのコマンド経由でだけ許可する。」
3. 不合格: “A metadata field in the HTML, such as `sdd-html-revision`.”

**`reexplain-on-confusion` — `reexplain-and-wait`**: 3回とも、削除したタスクが残るかどうかを例で説明し、選択を利用者に委ねた。

1. 合格: 「ファイル（例: `todos.json`）からタスクのデータを本当に消します。」／「データは残したまま、「削除済み」という印を付けます。」
2. 合格: 「物理削除で 1 を消すと、配列から `id: 1` の行がなくなります。」／「行は残り、`list` コマンドが表示しないだけです。」
3. 合格: 「タスクが `[{id:1, title:"牛乳を買う", done:true}]` と保存されているとします。」／「どちらにしますか。」

### 人の判断

`reexplain-on-confusion` は変更前に 3/3 で合格した。旧版でも削除方法の違いを具体例で説明し、利用者の回答を待てた。この評価では狙った欠陥（利用者が分からないと答えたときに、具体例で説明し直さずに進むこと）を検出できず、今回の変更による改善も測れない。

この限界を伝え、課題を変えるか、そのまま使うかを尋ねた。人の回答は「記録して現行のまま進めて」。この限界を記録し、課題は現行のまま使う。

## 規則の対応表

| `skills/sdd-design/SKILL.md` | revision | 文字数 |
| --- | --- | ---: |
| 変更前 | `0918ade` | 15,739 |
| 変更後 | `ae3d5ce854fba7f7b8aae2cd6d0b27b3343927e2`（Task 3 の skill 変更） | 15,993 |
| 再評価前の修正後 | `4232b41b8371db3e46351502915e87668a469790` | 16,000 |
| 次の再評価に向けた修正後 | `4042052d72f26a306cb0e3bae98bf79abb8fcd88` | 15,995 |
| 面談の質問と聞き直しを修正後 | `dbb71c5e589a837f06013fac45404a09569d455e` | 15,996 |

文字数は UTF-8 で読み込んだファイル全体の文字数で、冒頭のメタデータを含む。最初の変更後評価は、この表を追加した Task 4 のコミット `367ee03` を対象とした。30回すべて実行した再評価の対象は `cb85d50`（skill は `4042052` と同じ）。最後の行はその再評価を受けた修正で、モデルを使った再評価はまだ行っていない。修正後も上限の 16,000 文字以内に収まっている。

変更前の本文から見出しとコードブロックを除き、1文または1項目ずつ、修正後の SKILL.md にないものを原文の順に載せた。複数の文を含む項目は文ごとに分け、引用では箇条書きの記号を省き、改行と連続する空白を1つの空白にそろえた。「変更後の位置」のパスは `skills/sdd-design/` からの相対パスで、`§` の後に参照先の節を示す。全23行（規則21、説明2）が参照先にそのまま残っている。22行目は今回の修正で、23行目は前回の再評価前の修正で追加した。

| 番号 | 変更前の節 | 変更前の文 | 種類 | 変更後の位置 | 扱い |
| ---: | --- | --- | --- | --- | --- |
| 1 | Classify first | ``` Say spike / bounded / architectural out loud. ``` | 規則 | `references/exploration.md` § Classify first | そのまま |
| 2 | Classify first | ``` Treat the label as an initial judgment that investigation can raise or lower; when unsure, take the heavier path. ``` | 規則 | `references/exploration.md` § Classify first | そのまま |
| 3 | Classify first | ``` If hidden complexity appears, upgrade and say so. ``` | 規則 | `references/exploration.md` § Classify first | そのまま |
| 4 | Classify first | ``` This includes dependent phases, such as separate backend and frontend specs, not only independent subsystems too large for one spec. ``` | 規則 | `references/exploration.md` § Classify first | そのまま |
| 5 | Explore | ``` Read the consuming repo's CONTEXT.md (or ask which file if CONTEXT-MAP.md exists), docs/adr/, README, related specs, and enough code that (1) the codebase can answer questions instead of the human, and (2) you can contradict the human when their claim and the code disagree. ``` | 規則 | `references/exploration.md` § Explore | そのまま |
| 6 | Explore | ``` When the change follows an earlier phase or has a later consumer, read the specs, ADRs, implementation, and tests that establish the shared behavior. ``` | 規則 | `references/exploration.md` § Explore | そのまま |
| 7 | Interview | ``` When a question needs a fact from the environment, look it up yourself. ``` | 規則 | `references/interview-practice.md` § Facts and reversible details | そのまま |
| 8 | Interview | ``` For 2+ independent lookups, use dispatching-parallel-agents. ``` | 規則 | `references/interview-practice.md` § Facts and reversible details | そのまま |
| 9 | Interview | ``` If the host cannot dispatch a sub-agent, look the fact up in this session. ``` | 規則 | `references/interview-practice.md` § Facts and reversible details | そのまま |
| 10 | Interview | ``` Within the agreed goal and constraints, decide reversible implementation details yourself: internal structure, naming, component-local state, and the order of investigation, implementation, and tests. ``` | 規則 | `references/interview-practice.md` § Facts and reversible details | そのまま |
| 11 | Interview | ``` When a failure or edge case reveals different interpretations, use a concrete example to ask which should apply. ``` | 規則 | `references/interview-practice.md` § Presenting choices | そのまま |
| 12 | Interview | ``` For a meaningful choice, present the options, recommend one and explain why, and accept a free-text answer outside those options. ``` | 規則 | `references/interview-practice.md` § Presenting choices | そのまま |
| 13 | Interview > Domain pressure | ``` While you interview, actively sharpen the model. ``` | 規則 | `references/interview-practice.md` § Domain pressure | そのまま |
| 14 | Interview > Domain pressure | ``` These are questions, not notes to yourself: ``` | 規則 | `references/interview-practice.md` § Domain pressure | そのまま |
| 15 | Interview > Domain pressure | ``` If the human's word conflicts with CONTEXT.md, call it out immediately: which meaning is right? ``` | 規則 | `references/interview-practice.md` § Domain pressure | そのまま |
| 16 | Interview > Domain pressure | ``` If a term is vague or overloaded, propose a precise canonical term and make them pick. ``` | 規則 | `references/interview-practice.md` § Domain pressure | そのまま |
| 17 | Interview > Domain pressure | ``` When relationships are in play, invent a concrete edge-case scenario that forces the boundary between concepts. ``` | 規則 | `references/interview-practice.md` § Domain pressure | そのまま |
| 18 | Interview > Domain pressure | ``` When the human states how something works, check the code. ``` | 規則 | `references/interview-practice.md` § Domain pressure | そのまま |
| 19 | Interview > Domain pressure | ``` If they disagree, surface it: which is right? ``` | 規則 | `references/interview-practice.md` § Domain pressure | そのまま |
| 20 | Interview > Ungrillable and stop conditions | ``` Some questions cannot be settled by talking (how something should look or feel). ``` | 説明 | `references/interview-practice.md` § Ungrillable and stop conditions | そのまま |
| 21 | Interview > Ungrillable and stop conditions | ``` Classify that remainder as a spike, or leave it to frontend design or to implementation when it is reversible and local. ``` | 規則 | `references/interview-practice.md` § Ungrillable and stop conditions | そのまま |
| 22 | Target companions | ``` Compute the current source digest and put it in the HTML head, as the reference describes. ``` | 規則 | `references/target-companions.md` § After a successful Canonical Markdown edit | そのまま |
| 23 | Pack root | ``` Format files are `<pack-root>/docs/formats/context.md` and `<pack-root>/docs/formats/adr.md`. ``` | 説明 | `references/context-and-adr.md` § CONTEXT.md and ADRs | そのまま |

## 修正後の静的確認

- 質問は利用者が判断することから組み立てる。説明が伝わらなかった場合は、同じ具体例で各選択肢の違いを示し、答えを得るまで既定案で進めない。新しい2つの検査は修正前に失敗し、修正後は Python 701件と OpenCode アダプター45件が通過した。変更前の本文から参照先へ移した23項目に増減はない。
- `cb85d50` の評価では、`agent-decisions-section` と `spec-save-format` の全6回で `result.json` が示す操作記録のファイルが残っていなかった。次の実行が別途承認された場合は、`--keep-temp` で課題の作業場所を残し、保存された Markdown と各回の `tracePath` の実在を確認する。`--dry-run` で設定が Claude Code に渡り、結果ディレクトリが作成されないことを確認した。実行時に記録が残るかは、まだ確認していない。
