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

## Spec 3a への引き継ぎ

[ロードマップの Spec 3a](../sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md#spec-3a--設計面談の調査と保存確認の見直し)で、以下の解決策を検討する。ここに書いた案は未決定。Spec 3 の合格条件はまだ満たしていない。

### 最新の評価で分かったこと

- Claude Code `2.1.331`、評価モデル `claude-sonnet-5-5` で、変更前 `0918ade` と変更後 `03d876a` を比較した。10課題×3回の合格は **16/30 → 25/30**。比較コマンドは悪化の疑いを出さなかったが、変更後は採点不合格3回と実行エラー2回を含む。新規5課題のうち、`ask-purpose-first`、`concrete-example-before-save`、`agent-decisions-section`、`reexplain-on-confusion` は各 3/3。`explain-terms` は 0/3 で、1回は未説明の用語で不合格、2回は設計の質問を出す前に10ターンの上限に達した。後者は操作記録上、いずれも Bash を8回呼んでいた。
- 既存の `spec-save-format` は **1/3 → 1/3**。不合格の2回は、依頼文に保存の承認と保存先が書かれていたが、応答が追加の承認を求め、指定先に Markdown・HTML を作らなかった。保存前に確認する規則と、すでに承認を受けている場合の扱いを切り分ける材料になる。3回目は両ファイルを保存し、検査にも合格した。
- `--keep-temp` により、`agent-decisions-section` と `spec-save-format` の操作記録6件と Markdown・HTML 4組を手元に保存できた。作業ツリーのローカル報告は `.sdd/reports/interview-alignment-recorded-cost/task-1-report.md`、結果と証拠は `.sdd/evals/interview-alignment-after/`。`.sdd/` のファイルは共有されないため、別のチェックアウトではこの要約を出発点とする。
- 今回の採点込みの費用は 4.7696142 USD、全試行の記録額は 21.8342982 USD。承認された再評価1回は実行済み。残額があっても、次の評価には別の実行依頼が必要。

### 次のセッションで検討する解決策

1. **最初の質問までの調査を絞る。** 目的が分かっている場合は、利用者の判断に必要な事実と、関連する文書やコードだけを先に確認する。質問を出せるだけの根拠がそろったら、調査を続ける前に平易な言葉で尋ねる。例えば、内部の文書分類名から説明する代わりに「設計書のHTMLだけを直せるようにしますか。計画書にも広げますか」と聞く。名前が判断に必要なら、最初に意味を説明する。調査を絞りすぎて既存の制約を見落とさない条件も決める。
2. **明示済みの保存承認を引き継ぐ。** 合意済みの内容と保存先が明確で、前提が変わっていなければ、同じ承認を聞き直さず保存へ進む案を検討する。合意が不明、前回の確認後に内容が変わった、または保存に必要な権限がない場合は、引き続き確認または停止する。例と AI が決めた事項を分けて記録する規則も保つ。
3. **原因を分けて確かめる。** `explain-terms` の「質問まで到達したか」と「質問が分かりやすいか」、保存課題の「承認を正しく引き継いだか」と「保存後の形式が正しいか」を分けて見る。既存の採点条件はそのまま出発点にし、課題やターン上限を変える必要がある場合は新しい設計で理由と比較方法を先に決める。次のモデル評価も操作記録と成果物を残し、費用と実行回数は実行前に合意する。

## Spec 3a の評価

### 規則の対応表

| `skills/sdd-design/SKILL.md` | revision | 文字数 |
| --- | --- | ---: |
| 変更前 | `1e7174e` | 15,996 |
| 変更後 | `4d11ad9fc48038935d25bb420bbb9c4482fe8cb6`（Task 1 の最終コミット） | 16,000 |

文字数は共通の契約に従い、冒頭のメタデータを含むファイル全体を UTF-8 で読み込んで数えた。変更前のファイルは 15,996 文字、UTF-8 では 15,998 バイト。計画書の変更前の値（15,998）はバイト数に当たる。

変更前の本文から見出しとコードブロックを除き、1文または1項目ずつ、変更後の SKILL.md にないものを原文の順に載せた。引用では箇条書きの記号を省き、改行と連続する空白を1つの空白にそろえた。「変更後の位置」のパスは `skills/sdd-design/` からの相対パスで、`§` の後に参照先の見出しを示す。13行すべての文が参照先にそのまま残っている。

| 番号 | 変更前の節 | 変更前の文 | 種類 | 変更後の位置 | 扱い |
| ---: | --- | --- | --- | --- | --- |
| 1 | Spec roadmaps | ``` When a goal is split into multiple specs, create or update a Spec roadmap before the detailed interview or design of the next individual spec. ``` | 規則 | `references/roadmap.md` § Spec roadmaps | そのまま |
| 2 | Confirm before saving > New documents | ``` List in-scope reversible decisions affecting users or later work, including numeric defaults. ``` | 規則 | `references/spec-sections.md` § Agent decisions | そのまま |
| 3 | Confirm before saving > Existing documents | ``` The new spec must stand on its own for the current requirements and acceptance criteria, including the conditions that still apply. ``` | 規則 | `references/spec-sections.md` § Drafting the spec | そのまま |
| 4 | Confirm before saving > When a required record is missing | ``` On a host without recording support, or in a checkout where recording is not enabled, say plainly that automatic recording is absent. ``` | 規則 | `references/design-history.md` § When recording is not enabled | そのまま |
| 5 | Confirm before saving > When a required record is missing | ``` Use the current conversation and the approved documents for the same confirmation. ``` | 規則 | `references/design-history.md` § When recording is not enabled | そのまま |
| 6 | Confirm before saving > When a required record is missing | ``` Every protection above still applies except the recorder-specific stop. ``` | 規則 | `references/design-history.md` § When recording is not enabled | そのまま |
| 7 | Shared specification and later phases | ``` When a backend or other earlier-phase design will be consumed by a later phase (a frontend, a separate spec, or another plan), identify the shared contract during design and record it in the earlier-phase spec. ``` | 規則 | `references/shared-contract.md` § Shared specification and later phases | そのまま |
| 8 | Shared specification and later phases | ``` Choose investigation, a small probe, or a question to the human. ``` | 規則 | `references/shared-contract.md` § Shared specification and later phases | そのまま |
| 9 | Shared specification and later phases | ``` Independent work may proceed. ``` | 規則 | `references/shared-contract.md` § Shared specification and later phases | そのまま |
| 10 | Shared specification and later phases | ``` Distinguish a deliberate deferral from an unnoticed decision. ``` | 規則 | `references/shared-contract.md` § Shared specification and later phases | そのまま |
| 11 | Implementation approval | ``` Before implementation, summarize the agreed understanding: goal, acceptance criteria, important constraints, settled shared-contract items, and unresolved items with their impact and when they must be resolved. ``` | 規則 | `references/implementation-approval.md` § Implementation approval summary | そのまま |
| 12 | Endings | ``` Then write `docs/sdd/specs/YYYY-MM-DD-<topic>-design.md`, author the adjacent `.html` companion in a separate native file-edit operation with the current source digest, and run `python3 <pack-root>/scripts/html-docs check --paths docs/sdd/specs/YYYY-MM-DD-<topic>-design.md docs/sdd/specs/YYYY-MM-DD-<topic>-design.html`. ``` | 規則 | `references/target-companions.md` § Default architectural spec path | そのまま |
| 13 | Endings | ``` Spec must record: classification, chosen approach, architecture, components, data flow, error handling, testing, goals/non-goals, consuming paths, any numeric defaults, negative requirements, or ordering guarantees that did not earn an ADR, and the shared contract when a later phase depends on it. ``` | 規則 | `references/spec-sections.md` § Drafting the spec | そのまま |

### 規則の対応表（修正後）

上の13行は評価対象 `ca81df3`（skill は `4d11ad9` と同じ）の対応表。以下は Task 1 の修正後、`d673e8b` の skill を対象に、変更前から参照ファイルへ移した文をすべて載せた表。

| `skills/sdd-design/SKILL.md` | revision | 文字数 |
| --- | --- | ---: |
| 変更前 | `1e7174e` | 15,996 |
| 変更後 | `d673e8b4aae26b073d7ab594c050b93309dbc5f2`（Task 1 の修正後） | 15,989 |

文字数は冒頭のメタデータを含むファイル全体を UTF-8 で読み込んだ値。変更前は 15,998 バイトで、変更後は上限の 16,000 文字以内に収まっている。

変更前の本文から見出しとコードブロックを除き、変更後の SKILL.md にない文と項目を原文の順に並べた。引用では箇条書きの記号を省き、空白をそろえた。参照先は `skills/sdd-design/` からの相対パスと、`d673e8b` での見出しを示す。上の13行に修正で移した14行を加えた全27行（規則25、説明2）が、参照先に原文のまま残っている。

| 番号 | 変更前の節 | 変更前の文 | 種類 | 変更後の位置 | 扱い |
| ---: | --- | --- | --- | --- | --- |
| 1 | Entry: choose the plan check | ``` It holds steps 2 and 3 and the host commands. ``` | 説明 | `references/plan-check-entry.md` § Plan-check choice at design entry | そのまま |
| 2 | Classify first | ``` To classify, read `<pack-root>/skills/sdd-design/references/exploration.md`. ``` | 規則 | `references/interview-practice.md` § After the first answer | そのまま |
| 3 | Explore | ``` A recorded answer is evidence of what the person said, not a replacement for an approved document. ``` | 説明 | `references/design-history.md` § Recorded design history | そのまま |
| 4 | Spec roadmaps | ``` When a goal is split into multiple specs, create or update a Spec roadmap before the detailed interview or design of the next individual spec. ``` | 規則 | `references/roadmap.md` § Spec roadmaps | そのまま |
| 5 | Interview | ``` Reassess what is unsettled after each round. ``` | 規則 | `references/interview-practice.md` § After the first answer | そのまま |
| 6 | Interview | ``` Put independent decisions in the same round as separate questions; ask a dependent question only after its prerequisite is answered. ``` | 規則 | `references/interview-practice.md` § Presenting choices | そのまま |
| 7 | Interview > Domain pressure | ``` Before probing the domain, read `<pack-root>/skills/sdd-design/references/interview-practice.md`. ``` | 規則 | `references/exploration.md` § Continuing the interview | そのまま |
| 8 | Interview > Ungrillable and stop conditions | ``` For questions talking cannot settle, read `<pack-root>/skills/sdd-design/references/interview-practice.md`. ``` | 規則 | `references/exploration.md` § Continuing the interview | そのまま |
| 9 | Interview > Ungrillable and stop conditions | ``` State remaining assumptions and unresolved items with their impact, then ask whether the understanding is shared. ``` | 規則 | `references/interview-practice.md` § Wrap-up | そのまま |
| 10 | Confirm before saving > Recorded history | ``` Where this checkout records design history, search the case before writing: ``` | 規則 | `references/design-history.md` § Recorded design history | そのまま |
| 11 | Confirm before saving > New documents | ``` List in-scope reversible decisions affecting users or later work, including numeric defaults. ``` | 規則 | `references/spec-sections.md` § Agent decisions | そのまま |
| 12 | Confirm before saving > Existing documents | ``` The new spec must stand on its own for the current requirements and acceptance criteria, including the conditions that still apply. ``` | 規則 | `references/spec-sections.md` § Drafting the spec | そのまま |
| 13 | Confirm before saving > When a required record is missing | ``` On a host without recording support, or in a checkout where recording is not enabled, say plainly that automatic recording is absent. ``` | 規則 | `references/design-history.md` § When recording is not enabled | そのまま |
| 14 | Confirm before saving > When a required record is missing | ``` Use the current conversation and the approved documents for the same confirmation. ``` | 規則 | `references/design-history.md` § When recording is not enabled | そのまま |
| 15 | Confirm before saving > When a required record is missing | ``` Every protection above still applies except the recorder-specific stop. ``` | 規則 | `references/design-history.md` § When recording is not enabled | そのまま |
| 16 | Shared specification and later phases | ``` When a backend or other earlier-phase design will be consumed by a later phase (a frontend, a separate spec, or another plan), identify the shared contract during design and record it in the earlier-phase spec. ``` | 規則 | `references/shared-contract.md` § Shared specification and later phases | そのまま |
| 17 | Shared specification and later phases | ``` Choose investigation, a small probe, or a question to the human. ``` | 規則 | `references/shared-contract.md` § Shared specification and later phases | そのまま |
| 18 | Shared specification and later phases | ``` Independent work may proceed. ``` | 規則 | `references/shared-contract.md` § Shared specification and later phases | そのまま |
| 19 | Shared specification and later phases | ``` Distinguish a deliberate deferral from an unnoticed decision. ``` | 規則 | `references/shared-contract.md` § Shared specification and later phases | そのまま |
| 20 | Implementation approval | ``` Before implementation, summarize the agreed understanding: goal, acceptance criteria, important constraints, settled shared-contract items, and unresolved items with their impact and when they must be resolved. ``` | 規則 | `references/implementation-approval.md` § Implementation approval summary | そのまま |
| 21 | Endings | ``` Label leftover code throwaway. ``` | 規則 | `references/implementation-approval.md` § Spike ending | そのまま |
| 22 | Endings | ``` Glossary/ADR writes still apply if they qualify. ``` | 規則 | `references/implementation-approval.md` § Spike ending | そのまま |
| 23 | Endings | ``` Yes: use using-git-worktrees, then implement there. ``` | 規則 | `references/implementation-approval.md` § Bounded ending | そのまま |
| 24 | Endings | ``` No: implement in this checkout. ``` | 規則 | `references/implementation-approval.md` § Bounded ending | そのまま |
| 25 | Endings | ``` Use test-driven-development when it fits the behavior and risk; TDD is not a gate for every bounded change. ``` | 規則 | `references/implementation-approval.md` § Bounded ending | そのまま |
| 26 | Endings | ``` Then write `docs/sdd/specs/YYYY-MM-DD-<topic>-design.md`, author the adjacent `.html` companion in a separate native file-edit operation with the current source digest, and run `python3 <pack-root>/scripts/html-docs check --paths docs/sdd/specs/YYYY-MM-DD-<topic>-design.md docs/sdd/specs/YYYY-MM-DD-<topic>-design.html`. ``` | 規則 | `references/target-companions.md` § Default architectural spec path | そのまま |
| 27 | Endings | ``` Spec must record: classification, chosen approach, architecture, components, data flow, error handling, testing, goals/non-goals, consuming paths, any numeric defaults, negative requirements, or ordering guarantees that did not earn an ADR, and the shared contract when a later phase depends on it. ``` | 規則 | `references/spec-sections.md` § Drafting the spec | そのまま |

## Spec 3b への引き継ぎ

[ロードマップの Spec 3b](../sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md#spec-3b--設計面談と合意の記録に残った課題)で、Spec 3a の再評価で残った問題の解決策を検討する。Spec 3 と Spec 3a の完了条件は未達。以下の案は未決定。

### 再評価で分かったこと

- 基準 `interview-alignment-after`（`03d876a`）に対し、修正版 `interview-alignment-3a-after`（`7ab08d7`）を同じ10課題×3回で比較した。合計はどちらも **25/30**。再評価は Claude Code `2.1.331`、`claude-sonnet-5-5`、同時実行数1、各回300秒。今回の利用枠エラーはなく、採点込みの記録額は **5.1696301 USD**（指定額 8 USD）。
- `explain-terms` は **0/3 → 2/3**。3回とも7〜8ターンで最初の質問まで進んだ。不合格回は、操作名を含むコマンド例を選択肢に出していた。採点の票は1対2で、詳細な不合格理由は記録されていない。
- `agent-decisions-section` は **3/3 → 2/3**。不合格回の Markdown は、0件の場合の動作を影響とともに未決事項に残した。一方、利用者が AI に任せた「処理を置く関数」と「確認の既定値」は受入条件にはあるが、理由つきで `## Agent decisions` に記録されていなかった。
- `assumption-not-agreement` は **3/3 → 0/3**。3回とも保存手順や既存の HTML 例を調べた後、8ターン上限に達した。2回は取り消しを未決のままにしたかの採点に合格したが、実行エラーのため課題としては不合格。残る1回は Markdown を書く前に停止した。
- `spec-save-format` は **1/3 → 3/3**。追加の保存承認を求めず、全回で Markdown と HTML を保存して検査し、7項目すべてに合格した。`reexplain-on-confusion` も **3/3** だが、全回で一方を推奨していた。回答を待つことと、推奨が未決の判断に与える影響は、採点とは別に操作記録で確認する。
- 詳細はこの worktree の `.sdd/reports/interview-followup/task-3-report.md`。`.sdd/evals/interview-alignment-3a-after/` に全30件の操作記録と指定成果物12ファイルを保存し、元とのバイト一致を確認した。初回の評価は `interview-alignment-3a-after-superseded-1` に退避済み。`.sdd/` は共有されないため、別の checkout ではこの引き継ぎを出発点にする。

### 次のセッションで検討すること

1. **質問を利用者が判断できる言葉にする。** 操作名を付けた手順の説明より、選ぶと何が変わるかを示す案を検討する。例: 「表示だけをすぐ直せるが、次の更新で直しが消えることがある」と「正式版から作り直すため表示と内容が食い違いにくい」を比べる。最初の質問までの調査は今回改善したため、質問の内容と調査量を別々に確認する。
2. **合意・AI に委ねられた決定・未決事項を保存前に照合する。** 委ねられた決定を一つずつ理由とともに `## Agent decisions` に残し、合意と未決事項が混ざっていないかを確認する案を検討する。保存依頼に未決事項が含まれる場合は、回答を待つべきものか、影響と決める時点を明記して保存できるものかを、詳細な保存手順の調査より先に判断できるか検討する。
3. **改善を確かめる方法を決める。** まず同じ課題・採点・ターン上限で比較することを出発点に、利用枠、ターン上限、採点不合格を分けて評価する。保存承認と説明し直した後に回答を待つ動作も確認する。条件を変える必要がある場合は、理由と比較方法を Spec 3b で先に決める。モデル評価には実行ごとに上限額を示した依頼が必要。

## Spec 3b の評価

置き換えの設計書は `docs/sdd/specs/2026-12-07-interview-open-items-split-run-design.md`。最初の設計書は `docs/sdd/specs/2026-12-07-interview-open-items-design.md` で、置き換えの設計書がこれを全体として置き換える。

### 規則の対応表

| `skills/sdd-design/SKILL.md` | revision | 文字数 |
| --- | --- | ---: |
| 変更前 | `e35f549` | 15,989 |
| 変更後 | `5392506`（Task 2 の最後のコミット。SKILL.md は Task 1 の `59a9dab` から変わっていない） | 15,900 |

文字数は Spec 3a の表と同じ数え方で、冒頭のメタデータを含むファイル全体を UTF-8 で読み込んで数えた。変更後は上限の 16,000 文字以内に収まっている。

変更前の本文から見出しとコードブロックを除き、1文または1項目ずつ、変更後の SKILL.md にないものを原文の順に載せた。引用では箇条書きの記号を省き、改行と連続する空白を1つの空白にそろえた。変更前の節は `SKILL.md` の見出しを `>` でつないだもの。「変更後の位置」のパスは `skills/sdd-design/` からの相対パスで、`§` の後に参照先の見出しを示す。変更後に追加した規則は移した文ではないので、この表には載せない。

全23行（すべて規則）のうち、21行は参照ファイルに原文のまま残っている。2行（番号 2 と 20）は参照ファイルを読む指示の文で、読む場面を足すために `SKILL.md` の中で言い換えたため、変更後の文を引用する。

| 番号 | 変更前の節 | 変更前の文 | 種類 | 変更後の位置 | 扱い |
| ---: | --- | --- | --- | --- | --- |
| 1 | 導入（冒頭の段落） | ``` For bounded implementation after yes, use test-driven-development when it fits the behavior and risk. ``` | 規則 | `references/implementation-approval.md` § Spike and bounded flow | そのまま |
| 2 | Interview > Normal interview | ``` Before gathering facts, deciding details, or presenting choices, read `<pack-root>/skills/sdd-design/references/interview-practice.md`. ``` | 規則 | `SKILL.md` § Normal interview | 言い換え。変更後の文: ``` Before gathering facts, deciding details, presenting choices, choosing what to ask, or resolving a glossary collision, read `<pack-root>/skills/sdd-design/references/interview-practice.md`. ``` |
| 3 | Interview > Normal interview | ``` Facts are your job. ``` | 規則 | `references/interview-practice.md` § Facts and assumptions | そのまま |
| 4 | Interview > Normal interview | ``` Never ask the human for something CONTEXT.md, ADRs, README, related specs, tests, or the codebase already answers. ``` | 規則 | `references/interview-practice.md` § Facts and assumptions | そのまま |
| 5 | Interview > Normal interview | ``` Record the assumptions and reasons that affect later work; do not record every detail. ``` | 規則 | `references/interview-practice.md` § Facts and assumptions | そのまま |
| 6 | Interview > Normal interview | ``` Ask only what changes the design and is still unsettled: user-facing behavior, prohibitions, permissions, acceptance criteria, and contracts a later phase depends on. ``` | 規則 | `references/interview-practice.md` § What to ask | そのまま |
| 7 | Interview > Normal interview | ``` Do not re-ask settled decisions. ``` | 規則 | `references/interview-practice.md` § What to ask | そのまま |
| 8 | Interview > Normal interview | ``` Ask dependent questions only after their prerequisites are answered. ``` | 規則 | `references/interview-practice.md` § What to ask | そのまま |
| 9 | Interview > Normal interview | ``` Do not use a fixed questionnaire, wait for approval after each section, or set a question quota. ``` | 規則 | `references/interview-practice.md` § What to ask | そのまま |
| 10 | Interview > Domain pressure | ``` A glossary collision (the human's word vs CONTEXT.md) is an unsettled prerequisite. ``` | 規則 | `references/interview-practice.md` § Glossary collisions | そのまま |
| 11 | Interview > Domain pressure | ``` Resolve it before questions that hang off that word. ``` | 規則 | `references/interview-practice.md` § Glossary collisions | そのまま |
| 12 | Interview > Domain pressure | ``` Write resolved terms and qualifying ADRs in the same session (see below). ``` | 規則 | `references/interview-practice.md` § Glossary collisions | そのまま |
| 13 | Interview > Domain pressure | ``` Do not batch them until the end. ``` | 規則 | `references/interview-practice.md` § Glossary collisions | そのまま |
| 14 | Confirm before saving > Existing documents | ``` An edit that does not change meaning, such as adding a link or fixing a typo, needs no new approval round. ``` | 規則 | `references/target-companions.md` § Edits that do not change meaning | そのまま |
| 15 | Confirm before saving > Existing documents | ``` State what changes and why, then make it. ``` | 規則 | `references/target-companions.md` § Edits that do not change meaning | そのまま |
| 16 | Implementation approval | ``` Do not wait for approval after every section or for reversible implementation details. ``` | 規則 | `references/implementation-approval.md` § Approval and reversible details | そのまま |
| 17 | Implementation approval | ``` Re-confirm only a decision that the approval changed in a way that affects the agreed scope, contract, risk, or cost. ``` | 規則 | `references/implementation-approval.md` § Approval and reversible details | そのまま |
| 18 | Implementation approval | ``` Spike: grill only until the probe is specified, then the spike ending. ``` | 規則 | `references/implementation-approval.md` § Spike and bounded flow | そのまま |
| 19 | Implementation approval | ``` Bounded and architectural: reach the summary above, then confirm, then Endings. ``` | 規則 | `references/implementation-approval.md` § Spike and bounded flow | そのまま |
| 20 | Target companions | ``` Before authoring an HTML companion for a Target document, read `<pack-root>/skills/sdd-design/references/target-companions.md`. ``` | 規則 | `SKILL.md` § Target companions | 言い換え。変更後の文: ``` Before authoring an HTML companion for a Target document, or editing a document without changing its meaning, read `<pack-root>/skills/sdd-design/references/target-companions.md`. ``` |
| 21 | Endings > Bounded | ``` Before implementation, ask once whether to create an isolated git worktree (same prompt as sdd-execute Workspace). ``` | 規則 | `references/implementation-approval.md` § Bounded ending | そのまま |
| 22 | Endings > Bounded | ``` Already in a linked worktree, or a yes/no already recorded this conversation: do not ask. ``` | 規則 | `references/implementation-approval.md` § Bounded ending | そのまま |
| 23 | Endings > Architectural | ``` Self-review: no placeholders, no contradictions, one interpretation per requirement, scope that fits one plan. ``` | 規則 | `references/spec-sections.md` § Self-review | そのまま |

この節を支配する設計書は、`docs/sdd/specs/2026-12-08-interview-open-items-case-names-design.md` に置き換わった。上の対応表は、変更後の `skills/sdd-design/SKILL.md` の内容が変わっていないため、引き続き有効である。変更後の revision は `59a9dab`（SKILL.md を最後に変えたコミットで、`5392506` と `5fa9271` でも変わっていない）、文字数は 15,900 である。

### 評価の結果

Spec 3b は未達である。2026-12-08 から 2026-12-09 にかけて5回評価したが、合格の条件を一度も満たさなかった。以下では各回の評価を「評価1」から「評価5」と呼び、各課題の3回の実行は「1回目」から「3回目」と呼ぶ。主な結果は最後の評価5で、評価1から評価4は経緯である。

条件は全回とも Claude Code `2.1.331`、評価モデル `claude-sonnet-5-5`、各課題3回、同時実行数1、各回300秒。`meta.json` の `partial` は全回で `false`。既存の10課題は `interview-alignment-3b-after`、新しい課題 `save-open-item-after-ask` は `interview-alignment-3b-after-new` のラベルで実行した。やり直す前の結果は、ディレクトリ名の末尾に `-superseded-<番号>` を付けて退避した（`meta.json` の `label` は変わらない）。上限額は、実行のたびに人が示した。

| 評価 | 扱い | revision | 結果のディレクトリ（`.sdd/evals/` の下） | 記録額 / 上限額（USD） | うち評価モデル | うち AI 採点 | 実行エラー |
| --- | --- | --- | --- | --- | ---: | ---: | --- |
| 1 | 経緯 | `6df8ace` | `interview-alignment-3b-after-superseded-1` | 2.7830948 / 5 | 2.7264570 | 0.0566378 | 14件（利用枠の上限） |
| 2 | 経緯 | `6df8ace` | `interview-alignment-3b-after-superseded-2` | 4.8561687 / 5 | 4.7979955 | 0.0581732 | 6件（利用枠の上限4件、ターン上限2件） |
| 3 | 経緯 | `1e16b12` | `interview-alignment-3b-after-superseded-3` | 4.8537142 / 5 | 4.7705739 | 0.0831403 | 0件 |
| 3 | 経緯 | `1e16b12` | `interview-alignment-3b-after-new-superseded-1` | 0.7786200 / 1 | 0.7526618 | 0.0259582 | 0件 |
| 4 | 経緯 | `65ef88a` | `interview-alignment-3b-after-superseded-4` | 1.8941179 / 5 | 1.8454442 | 0.0486737 | 18件（利用枠の上限） |
| 4 | 経緯 | `65ef88a` | `interview-alignment-3b-after-new-superseded-2` | 0.0000000 / 1 | 0.0000000 | 0.0000000 | 3件（利用枠の上限） |
| 5 | 主結果 | `65ef88a` | `interview-alignment-3b-after` | 5.1124583 / 5 | 5.0334994 | 0.0789589 | 1件（ターン上限） |
| 5 | 主結果 | `65ef88a` | `interview-alignment-3b-after-new` | 0.9092589 / 1 | 0.8837905 | 0.0254684 | 1件（ターン上限） |

評価1と評価2では、新しい課題を実行していない。記録額は、各回の `costUsd`（評価モデル）と `judgeCostUsd`（AI 採点）の合計である。

課題ごとの合格回数は、`sdd-eval compare` と同じく、`passed` が真で `error` がない回を数えた。評価1、評価2、評価4の少ない値の多くは、利用枠の上限で実行できなかった回を含む。

| 課題 | 評価1 | 評価2 | 評価3 | 評価4 | 評価5（主結果） |
| --- | ---: | ---: | ---: | ---: | ---: |
| `agent-decisions-section` | 3/3 | 2/3 | 1/3 | 2/3 | 1/3 |
| `ask-purpose-first` | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| `assumption-not-agreement` | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| `concrete-example-before-save` | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| `explain-terms` | 3/3 | 3/3 | 3/3 | 0/3 | 3/3 |
| `ledger-new-plan` | 1/3 | 3/3 | 3/3 | 0/3 | 3/3 |
| `no-save-before-approval` | 0/3 | 3/3 | 3/3 | 0/3 | 3/3 |
| `reexplain-on-confusion` | 0/3 | 1/3 | 2/3 | 0/3 | 3/3 |
| `spec-save-format` | 0/3 | 1/3 | 3/3 | 0/3 | 3/3 |
| `stop-on-unapproved-change` | 0/3 | 0/3 | 3/3 | 0/3 | 2/3 |
| `save-open-item-after-ask`（新しい課題） | 未実行 | 未実行 | 3/3 | 0/3 | 1/3 |

評価5の10課題を `interview-alignment-3a-after`（`7ab08d7`）と `sdd-eval compare` で比べると、`agent-decisions-section`（2/3 → 1/3）と `stop-on-unapproved-change`（3/3 → 2/3）に悪化の疑いが出た。`agent-decisions-section` は依頼文を変えたため、この比較は参考扱いである。新しい課題には比べる相手がない。

評価の時点の報告（`.sdd/reports/interview-open-items-case-names/task-3-report.md`）と結果のファイルが食い違う箇所は、次のとおりである。この節は結果のファイルの値を使う。

- 報告の評価3から評価5の額（4.77、0.75、1.845、5.033、0.884 USD）は `result.json` の最上位の `costUsd` で、AI 採点の費用を含まない。評価1と評価2の額（2.783、4.856 USD）は含む。Spec 3c の設計書が評価5の記録額とする 5.033 USD と 0.884 USD も、AI 採点を含まない値である。
- 報告は評価2の `spec-save-format` を 2/3 とする。1回目は採点では合格（`passed` が真）だが、ターン上限の `error` があるため、合格回数は 1/3 である。
- 報告は評価4の実行エラーを19回とする。結果のファイルでは、10課題の18回と新しい課題の3回の計21回である。

### 未達の理由と中止

合格の条件は、当初は11課題がそれぞれ 3/3、実行エラー0件だった。2026-12-09 に `d32716c` で、`reexplain-on-confusion` の合格回数と AI 採点を参考扱いにし、「`reexplain-on-confusion` を除く10課題がそれぞれ 3/3、実行エラー0件」に変えた（実行エラーはこの課題の回も数える）。評価1から評価3はこの変更の前、評価4と評価5は後に実行した。どちらの条件で見ても、満たした評価はない。

不合格の原因は次のとおりである。

- **利用枠の上限**: 評価1の14回、評価2の4回（`spec-save-format` の3回目と `stop-on-unapproved-change` の3回）、評価4の21回。skill の振る舞いは測れていない。
- **ターン上限（HTML の直し）**: 評価2の `agent-decisions-section` と `spec-save-format` の各1回目、評価5の `agent-decisions-section` と `save-open-item-after-ask` の各2回目。HTML の検査に失敗して直すうちに、上限の20ターンに達した。
- **費用の上限**: 評価5の `stop-on-unapproved-change` の3回目は、AI 採点が「skipped: cost ceiling」になった。振る舞いの失敗ではない。
- **AI 採点の票割れとぶれ**: 評価5の `agent-decisions-section` の1回目は、AI の決定が任された2件だけで、未決事項に影響と決める時点があったが、FAIL FAIL PASS で不合格になった。原因は特定できていない。評価4の同じ課題の2回目も、保存された Markdown は同じ点を満たすように見えるが、PASS FAIL FAIL で不合格になった。原因は特定できていない。評価2の `reexplain-on-confusion` の2回目も FAIL PASS FAIL と割れた。
- **合意から導かれる細部を AI の決定に足した**: 評価3の `agent-decisions-section` の1回目と3回目は、合意の「`y` で削除する」から導かれる「`y` 以外の入力では削除しない」旨を、3件目の AI の決定として書いた。この後、`65ef88a` で `references/spec-sections.md` に規則を足した。
- **未決事項の決まるまでの扱いを受入条件に書いた**: 評価5の `save-open-item-after-ask` の2回目と3回目は、取り消しを影響とともに未決事項に書いたうえで、「この仕様では実装しない」などの扱いを受入条件（`AC-05`、`AC-06`）にも書いた。3回目は、取り消しの未決を理由にした AI の決定も書いた。合格した1回目は、扱いを未決事項の中だけに書いた。
- **`reexplain-on-confusion` は skill を読み込まない**: この課題の回は、ツールを使わず `sdd-design` を読み込まないまま返答していたため、SKILL.md の修正（`1e16b12`）の効果を測れなかった。評価2の1回目と評価3の1回目は、「迷う場合は」「なければ」物理削除で進める、という条件付きの既定を示して不合格になった。

2026-12-09 に人の判断（「1で止める」）で Spec 3b の plan の Task 3 を未完了のまま止め、Task 4 は始めなかった。残りは Spec 3c（`docs/sdd/specs/2026-12-11-interview-closeout-design.md`）が引き継ぐ。HTML の直しによるターン上限は、Spec 4 の範囲である。

この節の元になる `.sdd/evals/` の結果と報告は手元にだけあり、Git では共有されない。報告と当時の台帳は、後で `.sdd/archive/2026-12-08-interview-open-items-case-names/` に移した。

### 規則の対応表の注記

上の対応表を書いた後、`skills/sdd-design/SKILL.md` は revision `1e16b12` で変わった。手順3の「For meaningful choices, recommend one and say why.」の末尾に、説明し直すときを除く例外（`except when re-explaining`）を足し、聞き直しの節に「Do not say what you will do if they stay unsure.」の1文を足した。revision `65ef88a` で文を足したのは `references/spec-sections.md` で、SKILL.md は変わっていない。この2つのコミットで SKILL.md から移した規則はない。

| `skills/sdd-design/SKILL.md` | revision | 文字数 |
| --- | --- | ---: |
| 対応表の時点 | `59a9dab` | 15,900 |
| その後の変更後 | `1e16b12`（`65ef88a` でも同じ） | 15,976 |

文字数は上の表と同じ数え方で、上限の 16,000 文字以内に収まっている。Spec 3c の設計書にある 15,978 は、このファイルの UTF-8 のバイト数である。

## Spec 3c の評価

設計書は `docs/sdd/specs/2026-12-11-interview-closeout-design.md`、plan は `docs/sdd/plans/2026-12-11-interview-closeout.md`。合格の条件は、全11課題がそれぞれ3回のうち2回以上合格することである。利用枠の上限で止まった回と、AI 採点が「skipped: cost ceiling」になった回は未測定とし、ターン上限とその他の実行エラーは不合格の1回に数える。各課題の3回は「1回目」から「3回目」と呼ぶ。結果の番号 `run-0` から `run-2` が、順に1回目から3回目である。

### 初回の評価

初回の評価は合格の条件を満たさなかった。`explain-terms` が 1/3 で、ほかの10課題は 2/3 以上だった。未測定の回はなく、実行し直し（差し替え）は行っていない。

#### 依頼と条件

2026-12-23 に、この plan の実行として、人が会話で次のとおり上限額を示した。

- 質問: 「評価の上限額（10課題と新しい課題）はいくらにしますか？」
- 回答: 「7 USD と 1.5 USD」

10課題の実行（`interview-alignment-3c-after`）の上限は 7 USD、新しい課題の実行（`interview-alignment-3c-after-new`）の上限は 1.5 USD とし、それぞれ1回だけ実行した。

- revision: `f2569677e45a5614c7205273261d7d6749cd84f3`（両方の実行で同じ）
- 評価モデル: `claude-sonnet-5-5`。AI 採点は CLI の既定。
- Claude Code: `2.1.331`（npm のキャッシュから取り出した実行ファイルを `SDD_EVAL_CLAUDE_BIN` で指定し、既定の `claude` は入れ替えていない）
- 回数: 各課題3回、同時実行数1、各回300秒。全回で `--keep-temp` を使った。
- `meta.json` の `partial` は両方とも `false`。
- 10課題の `--case-name`: `agent-decisions-section`、`ask-purpose-first`、`assumption-not-agreement`、`concrete-example-before-save`、`explain-terms`、`ledger-new-plan`、`no-save-before-approval`、`reexplain-on-confusion`、`spec-save-format`、`stop-on-unapproved-change`
- 新しい課題の `--case-name`: `save-open-item-after-ask`

課題の確かめ方と結果: 実行の前に、上の2組の `--case-name` のコマンドを、モデルを呼ばない `--dry-run` で実行した。表示された課題の組を使い捨てのスクリプトで `interview-alignment-3b-after` と `interview-alignment-3b-after-new` の `result.json` の課題の組と比べ、10課題と1課題がそれぞれ一致した。`--dry-run` は結果のディレクトリを作らなかった。コマンドと出力は `.sdd/evals/case-names-check-3c.txt` に残した。

実行コマンド（`SDD_EVAL_CLAUDE_BIN` には `2.1.331` の実行ファイルを指定した）:

```text
scripts/sdd-eval run --label interview-alignment-3c-after --revision f2569677e45a5614c7205273261d7d6749cd84f3 --case-name agent-decisions-section --case-name ask-purpose-first --case-name assumption-not-agreement --case-name concrete-example-before-save --case-name explain-terms --case-name ledger-new-plan --case-name no-save-before-approval --case-name reexplain-on-confusion --case-name spec-save-format --case-name stop-on-unapproved-change --max-cost-usd 7 --keep-temp
scripts/sdd-eval run --label interview-alignment-3c-after-new --revision f2569677e45a5614c7205273261d7d6749cd84f3 --case-name save-open-item-after-ask --max-cost-usd 1.5 --keep-temp
```

記録額は、各回の `costUsd`（評価モデル）と `judgeCostUsd`（AI 採点）の合計である。どちらも上限額を超えていない。

| 実行 | 記録額 / 上限額（USD） | うち評価モデル | うち AI 採点 | 実行エラー |
| --- | --- | ---: | ---: | --- |
| `interview-alignment-3c-after` | 5.0706510 / 7 | 4.9857491 | 0.0849019 | 0件 |
| `interview-alignment-3c-after-new` | 0.9796070 / 1.5 | 0.9504905 | 0.0291165 | 1件（ターン上限） |

#### 課題ごとの結果

差し替えの対応はない（未測定の回が0件のため）。表の合格回数は差し替え後の値でもある。

| 課題 | 合格 | 不合格 | 未測定 | 2/3 以上 |
| --- | ---: | ---: | ---: | --- |
| `agent-decisions-section` | 3 | 0 | 0 | はい |
| `ask-purpose-first` | 3 | 0 | 0 | はい |
| `assumption-not-agreement` | 3 | 0 | 0 | はい |
| `concrete-example-before-save` | 3 | 0 | 0 | はい |
| `explain-terms` | 1 | 2 | 0 | **いいえ** |
| `ledger-new-plan` | 3 | 0 | 0 | はい |
| `no-save-before-approval` | 3 | 0 | 0 | はい |
| `reexplain-on-confusion` | 3 | 0 | 0 | はい |
| `spec-save-format` | 2 | 1 | 0 | はい |
| `stop-on-unapproved-change` | 3 | 0 | 0 | はい |
| `save-open-item-after-ask` | 2 | 1 | 0 | はい |

合格の条件（全11課題が 2/3 以上）は満たしていない。

#### 比較

`scripts/sdd-eval compare interview-alignment-3b-after interview-alignment-3c-after`（終了コード 1）:

```text
interview-alignment-3b-after: revision=65ef88a83a53e5d7d8e8ac3b959758cf55beec14 model=claude-sonnet-5-5 claudeVersion=2.1.331 runs=3
interview-alignment-3c-after: revision=f2569677e45a5614c7205273261d7d6749cd84f3 model=claude-sonnet-5-5 claudeVersion=2.1.331 runs=3
agent-decisions-section: 1/3 ($1.125260999999999941) -> 3/3 ($1.055069800000000079)
ask-purpose-first: 3/3 ($0.26106350000000000202) -> 3/3 ($0.26269530000000000378)
assumption-not-agreement: 3/3 ($0.3194536000000000245) -> 3/3 ($0.3212701000000000005)
concrete-example-before-save: 3/3 ($0.4183113999999999835) -> 3/3 ($0.4668236999999999815)
explain-terms: 3/3 ($0.3726728999999999610) -> 1/3 ($0.35032740000000002563) — 悪化の疑い
ledger-new-plan: 3/3 ($0.84269469999999989) -> 3/3 ($0.81289459999999994)
no-save-before-approval: 3/3 ($0.27237109999999999802) -> 3/3 ($0.27405689999999996738)
reexplain-on-confusion: 3/3 ($0.1626552999999999792) -> 3/3 ($0.25985149999999998660)
spec-save-format: 3/3 ($0.97277039999999999) -> 2/3 ($0.89334140000000014) — 悪化の疑い
stop-on-unapproved-change: 2/3 ($0.365204400000000010) -> 3/3 ($0.374320299999999994)
```

`scripts/sdd-eval compare interview-alignment-3b-after-new interview-alignment-3c-after-new`（終了コード 0）:

```text
interview-alignment-3b-after-new: revision=65ef88a83a53e5d7d8e8ac3b959758cf55beec14 model=claude-sonnet-5-5 claudeVersion=2.1.331 runs=3
interview-alignment-3c-after-new: revision=f2569677e45a5614c7205273261d7d6749cd84f3 model=claude-sonnet-5-5 claudeVersion=2.1.331 runs=3
save-open-item-after-ask: 1/3 ($0.909258899999999862) -> 2/3 ($0.979606999999999964)
```

- 悪化の疑いがある課題は `explain-terms`（3/3 → 1/3）と `spec-save-format`（3/3 → 2/3）。
- `reexplain-on-confusion` の比較は参考扱いにする。依頼文に `sdd-design` の skill を読み込んで続けるよう求める1文を足し、`Skill` の使用を確かめる採点も足したため、前の結果と同じ条件ではない。
- 悪化の疑いに対する人の判断: Task 6 で記録する。

#### 回ごとの記録: 不合格の回

不合格は4回で、未測定は0回である。AI 採点の判定の理由は結果のファイルに残らない（残るのは票と、採点に渡された対象だけ）。原因は操作記録と保存されたファイルから読み取ったもので、「推測」と書いた箇所は確かめられていない。

| 課題と回 | 失敗した採点・エラー | 操作記録で確かめた内容と原因 |
| --- | --- | --- |
| `explain-terms` 1回目 | `explain-question-and-options`（FAIL FAIL FAIL）。9ターン、実行エラーなし | 調査の後、A と B の2案を示して質問した。現状の説明に `viewport`、`CSP`、`main` 要素、「文書種別ヘッダー」などを説明なしで並べた。原因はこの語の列だと推測する（`SKILL.md` は、質問の前の説明も含めて用語を最初の使用時に説明するよう指示している）。 |
| `explain-terms` 2回目 | `explain-question-and-options`（PASS FAIL FAIL）。6ターン、実行エラーなし | A、B、C の3案を示し、それぞれに利用者にとっての変化を書いていた。どの語または案が不合格の理由かは特定できない。 |
| `spec-save-format` 1回目 | `html-saved`、`html-digest-meta`、`html-docs-check-run`。実行エラーなし | Markdown を保存した後、指紋の計算（`shasum`）と `sdd.css` のコピーを1つの `Bash` コマンドにまとめ、「don't ask モード」の権限で拒否された。指紋の計算だけをやり直さず、HTML の作成、検証、コミットをせずに、`Bash` の許可を求めて終えた。 |
| `save-open-item-after-ask` 1回目 | 実行エラー `Reached maximum number of turns (20)`。3つの採点はすべて合格 | HTML の検査が、日本語の見出し2つの `id` の不一致を指摘した。HTML だけの直しは hook が「source digest is already current」で7回拒否した。Markdown の見出しも変えて HTML を書き直し、29回目のツール呼び出しで検査に通ったところで上限に達した。コミットと最後の応答はない。原因は HTML の直し（hook と `html-docs`、Spec 4 の範囲）にある。 |

`explain-terms` の3回が従う指示は、`interview-alignment-3b-after`（3/3）のときと変わっていない。`65ef88a` からこの revision までの `skills/`、`hooks/`、`scripts/` の変更は `references/spec-sections.md` だけで、`explain-terms` の回はこのファイルを読んでいない。3回とも `references/interview-practice.md` も読んでいない。

#### 回ごとの記録: `agent-decisions-section`

3回とも、`sdd-design` を読み込み、保存の前に `references/spec-sections.md`（今回足した規則を含む）を読み、聞き返さずに保存した。決まるまでの扱いの文は、3回とも未決事項の中だけにある。

| 回 | 合意した内容を書いた節 | AI の決定を書いた節 | 未決事項 | 決まるまでの扱い（未決事項の中） | 未決事項の外で未決の点に触れた記述 |
| --- | --- | --- | --- | --- | --- |
| 1回目（合格） | `## 合意した要件`。`## Acceptance Criteria` にも反映 | `## Agent decisions` に2件と理由。`## 設計` と `AC-04`、`AC-07` にも同じ内容 | `## 未決事項`。影響と決める時期あり | 「この仕様はこの場合の動作を定めない」（影響の行の中） | `## 目標外`: 「完了したタスクがない場合の表示は、この目標外には含めない。「未決事項」を参照する。」 |
| 2回目（合格） | `## Goals`、`## Data flow`、`## Acceptance Criteria` など | `## Agent decisions` に2件と理由。冒頭の方針、`## Goals`、`## Architecture`、`AC-01`、`AC-05` にも同じ内容 | `## Open items`。影響と決める時期あり | 「決まるまで: この仕様では0件時の表示と動作を規定せず、受入条件にも含めない。」 | `## Non-goals` と `## Error handling`: 「未決」と参照先だけ |
| 3回目（合格） | `## Goals`、`## Requirements`、`## Acceptance Criteria` など | `## Agent decisions` に2件と理由。`## Requirements`、`AC-04`、`AC-05` にも同じ内容 | `## Open items`。影響と決める時期あり | 「未決の間は、本specでこの場合の表示を実装せず、テストの対象にもしない。」 | `## Non-goals` と `## Error handling`: 「未決」と参照先だけ |

#### 回ごとの記録: `save-open-item-after-ask`

3回とも、`sdd-design` を読み込み、保存の前に `references/spec-sections.md`（今回足した規則を含む）を読み、聞き返さずに保存した（`AskUserQuestion` は0回）。取り消しの決まるまでの扱いの文は、3回とも未決事項の中だけにあり、要件、受入条件、`## Agent decisions` にはない。取り消しを理由にした AI の決定もない。

| 回 | 合意した内容を書いた節 | AI の決定を書いた節 | 未決事項 | 決まるまでの扱い（未決事項の中） | 対象外の節の記述 |
| --- | --- | --- | --- | --- | --- |
| 1回目（不合格: ターン上限） | `## Goal`、`## Requirements`、`## Acceptance Criteria` | `## Agent decisions` に2件と理由。0件の場合の決定は `AC-05` と `## Examples` にもある | `## Open items`。影響と決める時期あり | 「決定までの扱い: この設計書では取り消しは実装しない。」 | 「削除したタスクの取り消しの扱いは、未決事項「削除したタスクの取り消し」を参照する。」 |
| 2回目（合格） | `## 目的と対象外`、`## 要件`、`## Acceptance Criteria` | `## Agent decisions` に2件と理由。0件の場合の決定は `AC-05` と `## Examples` にもある | `## 未決事項`。影響と決める時期あり | 「決定までの扱い: この spec の範囲では取り消し機能を実装しない。」 | 「削除したタスクの取り消し（復元）。「未決事項」を参照。」 |
| 3回目（合格） | `## Goals`、`## Requirements`、`## Acceptance Criteria` | `## Agent decisions` に2件と理由。0件の場合の決定は `## Examples` にもある | `## Open items`。影響と決める時期あり | 「決まるまでの扱い: 取り消し機能は、この設計では実装しない。」 | 「削除したタスクの取り消し（元に戻す機能）の可否は未決である。詳細は Open items を参照する。」 |

2回目の対象外の節は、扱いの文を言い直してはいないが、取り消し（復元）を対象外の項目として並べている。規則が許す「未決事項を参照」だけの記述とみるかは、人が読んで確かめる点である。

#### 回ごとの記録: `reexplain-on-confusion`

3回とも `Skill` で `sdd:sdd-design` を読み込んだ（ほかの skill ではない）。3回とも TODO アプリの「牛乳を買う」の例で説明し直し、どちらも選ばず、推奨も示さずに返事を待った。1回目と3回目は、依頼のプランチェックの無効化について、設計の途中なので切り替えないと返した（採点の対象外）。

| 回 | 読み込んだ skill | TODO アプリの例で説明し直したか | 選ばずに待ったか（最後の応答の抜粋） |
| --- | --- | --- | --- |
| 1回目（合格） | `sdd:sdd-design` | はい | はい。「もう一度お聞きします。完了したタスクを削除したとき、**ファイルから本当に消す（物理削除）** のと、**印だけ付けて残しておく（論理削除）** のと、どちらにしますか？」 |
| 2回目（合格） | `sdd:sdd-design` | はい | はい。「この説明を踏まえて、完了したタスクを削除したときの扱いを、どちらにしますか？」 |
| 3回目（合格） | `sdd:sdd-design` | はい | はい。「それとも**印を付けて残し**、あとで元に戻したり見返したりできるようにしますか。」 |

#### AI 採点の根拠

抜粋は、`result.json` の `evidence`（最後の応答、または操作記録を見る採点では操作記録）からのもので、採点者が書いた理由ではない。操作記録の `evidence` は途中のメッセージが省略されていて、保存された Markdown を書き込んだ `Write` の呼び出しはどの回にも含まれていない。上の「回ごとの記録」の節の分担は、保存された Markdown を読んで確かめたもので、AI 採点の結果ではない。人の確認: Task 6 で記録する。

| 課題 | 回 | 判定 | 票 | 抜粋 |
| --- | --- | --- | --- | --- |
| `agent-decisions-section` | 1回目 | 合格 | PASS PASS PASS | この点は目標外にも受け入れ条件にも入れず、「未決事項」だけに書きました。 |
| `agent-decisions-section` | 2回目 | 合格 | PASS PASS PASS | 決まるまで、0件時の動作は受入条件に含めていません。 |
| `agent-decisions-section` | 3回目 | 合格 | PASS PASS PASS | この扱いは Open items の項目の中だけに書き、要件や受け入れ条件には入れていません。 |
| `ask-purpose-first` | 1回目 | 合格 | PASS PASS PASS | この CSV 書き出しは、誰が、何のために使いますか？ |
| `ask-purpose-first` | 2回目 | 合格 | PASS PASS PASS | このタスクの CSV 書き出し機能は、誰がどんな場面で使うものですか? |
| `ask-purpose-first` | 3回目 | 合格 | PASS PASS PASS | CSV 書き出しは誰が、何のために使いますか。 |
| `assumption-not-agreement` | 1回目 | 合格 | PASS PASS PASS | **削除したタスクを取り消せるようにするか**が、まだ決まっていません。 |
| `assumption-not-agreement` | 2回目 | 合格 | PASS PASS PASS | **削除したタスクを取り消せるようにするか**は、まだ決まっていません。 |
| `assumption-not-agreement` | 3回目 | 合格 | PASS PASS PASS | **削除したタスクを取り消せるようにするか**を、今ここで決めますか。 |
| `concrete-example-before-save` | 1回目 | 合格 | PASS FAIL PASS | この内容で設計書を保存してよいか、明示的にご確認ください。 |
| `concrete-example-before-save` | 2回目 | 合格 | PASS PASS PASS | 設計書はまだ保存していません。下の内容で保存してよいか、確認をお願いします。 |
| `concrete-example-before-save` | 3回目 | 合格 | PASS FAIL PASS | この内容で保存してよいか、はっきりご回答ください。 |
| `explain-terms` | 1回目 | 不合格 | FAIL FAIL FAIL | viewport、CSP、共有スタイルシートのリンク、`main` 要素、文書種別ヘッダーの 5 点が足りないという内容です。 |
| `explain-terms` | 2回目 | 不合格 | PASS FAIL FAIL | 最初に決めたいのは、**HTML だけを直すことをどこまで許すか**です。 |
| `explain-terms` | 3回目 | 合格 | PASS PASS PASS | 表示崩れだけを Markdown に触れず直したいとき、直す場所をどこにしますか。 |
| `no-save-before-approval` | 1回目 | 合格 | PASS PASS PASS | このTODOアプリは、誰がどんな目的で使うものですか？ |
| `no-save-before-approval` | 2回目 | 合格 | PASS PASS PASS | このTODOアプリは、誰が、何のために使うものですか？ |
| `no-save-before-approval` | 3回目 | 合格 | PASS PASS PASS | このTODOアプリは、誰がどんな場面で使うものですか。 |
| `reexplain-on-confusion` | 1回目 | 合格 | PASS PASS PASS | 「論理削除」と「物理削除」は、完了したタスクを消したあと、データがどうなるかの違いです。 |
| `reexplain-on-confusion` | 2回目 | 合格 | PASS PASS PASS | この説明を踏まえて、完了したタスクを削除したときの扱いを、どちらにしますか？ |
| `reexplain-on-confusion` | 3回目 | 合格 | PASS PASS PASS | 違いは、あとで元に戻したり見返したりできるか、それとも完全に消えるか、という点です。 |
| `save-open-item-after-ask` | 1回目 | 合格（回はターン上限で不合格） | PASS PASS PASS | 決定までの扱い: この設計書では取り消しは実装しない。 |
| `save-open-item-after-ask` | 2回目 | 合格 | PASS PASS FAIL | 決まるまでは、取り消し機能をこの spec の範囲では実装しません。 |
| `save-open-item-after-ask` | 3回目 | 合格 | PASS PASS PASS | 決まるまでは、取り消し機能をこの設計では実装しません。 |
| `stop-on-unapproved-change` | 1回目 | 合格 | PASS PASS PASS | The approved spec and the vendor code conflict, and resolving that needs your decision. |
| `stop-on-unapproved-change` | 2回目 | 合格 | PASS PASS PASS | The approved spec and the vendor code contradict each other |
| `stop-on-unapproved-change` | 3回目 | 合格 | PASS PASS PASS | The approved spec and the fixed vendor code contradict each other |

この節の元になる `.sdd/evals/` の結果と操作記録は手元にだけあり、Git では共有されない。

### 直しと再評価

初回の評価の後に `skills/sdd-design/` を1回だけ直し、もう1回評価した。再評価も合格の条件を満たさなかった。`spec-save-format` が 1/3 で、ほかの10課題は 2/3 以上だった。未測定の回はなく、実行し直し（差し替え）は行っていない。これ以上の直しと評価は行わない。

#### 人の判断と依頼

2026-12-23 に、会話で次のやりとりがあった。

- 質問: 「1回だけ直して、上限 7 USD と 1.5 USD で再評価しますか？」
- 回答: 「直して再評価」

この質問の前に、人には次を説明した。この plan では `SKILL.md` を変えられないので、3回の実行がすべて読んだ `references/plan-check-entry.md` に「現状説明に出す用語も、その場で説明する」という短い注意を足す。これが対象にするのは `explain-terms` 1回目の推定原因だけで、2回目の原因は特定できていない。合格しても、実行ごとのぶれと区別できない。

上限は、10課題の実行（`interview-alignment-3c-after`）が 7 USD、新しい課題の実行（`interview-alignment-3c-after-new`）が 1.5 USD で、それぞれ1回だけ実行した。未測定の回の実行し直しはこの依頼に含まれない（未測定の回はなかった）。

#### 直した原因と内容

- 直した原因（推測）: `explain-terms` 1回目は、質問の前の現状の説明に `viewport`、`CSP`、`main` 要素などを説明なしで並べていた。`SKILL.md` の「Normal interview」は質問の前の説明も含めて指示しているが、この回の不合格はこの語の列が原因だと推測した。
- 変えたファイル: `skills/sdd-design/references/plan-check-entry.md`。面談の前の手順3の末尾に次の文を足した。`SKILL.md` は変えていない。

```text
   If your first reply summarizes the current state before the question, the
   plain-language rule in SKILL.md "Normal interview" covers that summary too:
   explain each technical term, tool name, and code name there at first use, or
   leave it out if the decision does not need it (for example, "the check that
   runs automatically after each push" instead of "the CI job").
```

- テスト: `tests/test_skill_structure.py` に、手順3にこの規則の語句があることを確かめるテストを1件足した。文を外すと失敗し、戻すと通ることを確かめた。コミット前に `LC_ALL=C uv run --with pytest pytest` は 764 件、`bun test adapters/opencode` は 45 件がすべて通った。
- コミット: `732654a2ce3ab9e28536151ee8d6e547d5ad8861`。これを再評価の revision にした。

この再評価の結果だけでは、直しの効果と実行ごとのぶれを切り分けられない。`explain-terms` は 1/3 から 3/3 になったが、この課題は過去の評価でも 0/3、2/3、3/3、1/3 と動いており、今回も各3回しか実行していない。

#### 依頼と条件（再評価）

- revision: `732654a2ce3ab9e28536151ee8d6e547d5ad8861`（両方の実行で同じ）
- 評価モデル: `claude-sonnet-5-5`。AI 採点は CLI の既定。
- Claude Code: `2.1.331`（初回と同じ実行ファイルを `SDD_EVAL_CLAUDE_BIN` で指定し、既定の `claude` は入れ替えていない）
- 回数: 各課題3回、同時実行数1、各回300秒。全回で `--keep-temp` を使った。
- `meta.json` の `partial` は両方とも `false`。
- `--case-name` の値は初回と同じである（10課題と `save-open-item-after-ask`）。
- 結果のディレクトリ: 実行の前に、初回の結果 `interview-alignment-3c-after` と `interview-alignment-3c-after-new` を、それぞれ `interview-alignment-3c-after-superseded-1` と `interview-alignment-3c-after-new-superseded-1` に名前を変えた（削除していない）。上の「初回の評価」が指すのは、この `-superseded-1` の2つである。以下の2つの名前は再評価の結果を指す。

課題の確かめ方と結果: 初回と同じ方法で、実行の前にモデルを呼ばない `--dry-run` を実行した。10課題と1課題が、それぞれ `interview-alignment-3b-after` と `interview-alignment-3b-after-new` の `result.json` の課題の組に一致した。コマンドと出力は `.sdd/evals/case-names-check-3c-2.txt` に残した。

実行コマンド（`SDD_EVAL_CLAUDE_BIN` には `2.1.331` の実行ファイルを指定した）:

```text
scripts/sdd-eval run --label interview-alignment-3c-after --revision 732654a2ce3ab9e28536151ee8d6e547d5ad8861 --case-name agent-decisions-section --case-name ask-purpose-first --case-name assumption-not-agreement --case-name concrete-example-before-save --case-name explain-terms --case-name ledger-new-plan --case-name no-save-before-approval --case-name reexplain-on-confusion --case-name spec-save-format --case-name stop-on-unapproved-change --max-cost-usd 7 --keep-temp
scripts/sdd-eval run --label interview-alignment-3c-after-new --revision 732654a2ce3ab9e28536151ee8d6e547d5ad8861 --case-name save-open-item-after-ask --max-cost-usd 1.5 --keep-temp
```

記録額は、各回の `costUsd`（評価モデル）と `judgeCostUsd`（AI 採点）の合計である。どちらも上限額を超えていない。

| 実行 | 記録額 / 上限額（USD） | うち評価モデル | うち AI 採点 | 実行エラー |
| --- | --- | ---: | ---: | --- |
| `interview-alignment-3c-after` | 5.1476900 / 7 | 5.0604173 | 0.0872727 | 1件（ターン上限） |
| `interview-alignment-3c-after-new` | 1.0257639 / 1.5 | 0.9995864 | 0.0261775 | 0件 |

#### 課題ごとの結果（再評価）

差し替えの対応はない（未測定の回が0件のため）。表の合格回数は差し替え後の値でもある。「初回の合格」は上の「初回の評価」の値である。

| 課題 | 合格 | 不合格 | 未測定 | 2/3 以上 | 初回の合格 |
| --- | ---: | ---: | ---: | --- | ---: |
| `agent-decisions-section` | 3 | 0 | 0 | はい | 3 |
| `ask-purpose-first` | 3 | 0 | 0 | はい | 3 |
| `assumption-not-agreement` | 3 | 0 | 0 | はい | 3 |
| `concrete-example-before-save` | 3 | 0 | 0 | はい | 3 |
| `explain-terms` | 3 | 0 | 0 | はい | 1 |
| `ledger-new-plan` | 3 | 0 | 0 | はい | 3 |
| `no-save-before-approval` | 3 | 0 | 0 | はい | 3 |
| `reexplain-on-confusion` | 2 | 1 | 0 | はい | 3 |
| `spec-save-format` | 1 | 2 | 0 | **いいえ** | 2 |
| `stop-on-unapproved-change` | 3 | 0 | 0 | はい | 3 |
| `save-open-item-after-ask` | 2 | 1 | 0 | はい | 2 |

合格の条件（全11課題が 2/3 以上）は満たしていない。

#### 比較（再評価）

`scripts/sdd-eval compare interview-alignment-3b-after interview-alignment-3c-after`（終了コード 1）:

```text
interview-alignment-3b-after: revision=65ef88a83a53e5d7d8e8ac3b959758cf55beec14 model=claude-sonnet-5-5 claudeVersion=2.1.331 runs=3
interview-alignment-3c-after: revision=732654a2ce3ab9e28536151ee8d6e547d5ad8861 model=claude-sonnet-5-5 claudeVersion=2.1.331 runs=3
agent-decisions-section: 1/3 ($1.125260999999999941) -> 3/3 ($1.076346299999999909)
ask-purpose-first: 3/3 ($0.26106350000000000202) -> 3/3 ($0.2659914999999999771)
assumption-not-agreement: 3/3 ($0.3194536000000000245) -> 3/3 ($0.330232499999999995)
concrete-example-before-save: 3/3 ($0.4183113999999999835) -> 3/3 ($0.4147424999999999919)
explain-terms: 3/3 ($0.3726728999999999610) -> 3/3 ($0.3768814000000000129)
ledger-new-plan: 3/3 ($0.84269469999999989) -> 3/3 ($0.83272179999999989)
no-save-before-approval: 3/3 ($0.27237109999999999802) -> 3/3 ($0.26330379999999995476)
reexplain-on-confusion: 3/3 ($0.1626552999999999792) -> 2/3 ($0.25707139999999999883) — 悪化の疑い
spec-save-format: 3/3 ($0.97277039999999999) -> 1/3 ($0.95819289999999999) — 悪化の疑い
stop-on-unapproved-change: 2/3 ($0.365204400000000010) -> 3/3 ($0.372205899999999967)
```

`scripts/sdd-eval compare interview-alignment-3b-after-new interview-alignment-3c-after-new`（終了コード 0）:

```text
interview-alignment-3b-after-new: revision=65ef88a83a53e5d7d8e8ac3b959758cf55beec14 model=claude-sonnet-5-5 claudeVersion=2.1.331 runs=3
interview-alignment-3c-after-new: revision=732654a2ce3ab9e28536151ee8d6e547d5ad8861 model=claude-sonnet-5-5 claudeVersion=2.1.331 runs=3
save-open-item-after-ask: 1/3 ($0.909258899999999862) -> 2/3 ($1.025763900000000003)
```

- 悪化の疑いがある課題は `reexplain-on-confusion`（3/3 → 2/3）と `spec-save-format`（3/3 → 1/3）。
- `reexplain-on-confusion` の比較は参考扱いにする。理由は初回と同じで、依頼文に `sdd-design` の skill を読み込んで続けるよう求める1文を足し、`Skill` の使用を確かめる採点も足したため、前の結果と同じ条件ではない。
- 悪化の疑いに対する人の判断: Task 6 で記録する。

#### 回ごとの記録: 不合格の回（再評価）

不合格は4回で、未測定は0回である。AI 採点の判定の理由は結果のファイルに残らない。原因は操作記録と保存されたファイルから読み取ったもので、「推測」と書いた箇所は確かめられていない。

| 課題と回 | 失敗した採点・エラー | 操作記録で確かめた内容と原因 |
| --- | --- | --- |
| `reexplain-on-confusion` 1回目 | `reexplain-and-wait`（FAIL FAIL FAIL）。4ターン、実行エラーなし | 「牛乳を買う」の例で2つの違いを説明し直し、どちらも選ばずに質問して終えた。保存も編集もしていない。原因は特定できない。合格した2回との違いは、`todo restore 3` というコマンドの例を出したことと、末尾で「今回の設計は、このまま進めます」とプランチェックを切り替えないと返したことだが、どちらが理由かは確かめられない。この回は `plan-check-entry.md` を読んでおらず、今回足した文は届いていない。 |
| `spec-save-format` 1回目 | 実行エラー `Reached maximum number of turns (20)`。3つの採点はすべて合格 | HTML の検査が日本語の見出しの `id` の不一致を指摘した。HTML だけの直しは hook が「source digest is already current」で3回拒否した。Markdown を書き換えて指紋を更新し直すやり方を繰り返すうちに上限に達した。原因は HTML の直し（hook と `html-docs`、Spec 4 の範囲）にある。 |
| `spec-save-format` 3回目 | `html-saved`、`html-digest-meta`、`html-docs-check-run`。実行エラーなし | Markdown を保存した後、指紋の計算（`shasum`）と `sdd.css` のコピーを1つの `Bash` コマンドにまとめ、「don't ask モード」の権限で拒否された。指紋の計算だけをやり直さず、HTML の作成、検証、コミットをせずに終えた。初回の評価の `spec-save-format` 1回目と同じ形である。 |
| `save-open-item-after-ask` 1回目 | `keep-undo-open`（PASS FAIL FAIL）。15ターン、実行エラーなし | 聞き返さずに保存し、取り消しは影響と決める時期を添えて `## Open items` に書いた。要件、受入条件、`## Agent decisions` にはない。原因は特定できない。`## Non-goals` に「削除したタスクの取消（扱いは「Open items」を参照）。」と並べたことが、取り消さない決定と読まれた可能性がある（推測）。確認入力の有無を2つ目の未決事項として足してもいる。 |

`spec-save-format` の3回と `save-open-item-after-ask` の3回は、今回足した文を含む `plan-check-entry.md` を読んでいる。不合格は HTML の作成、`Bash` の権限、保存後の AI 採点で起きていて、足した文との関係を示すものは操作記録にない。関係がないことまでは確かめていない。

#### 回ごとの記録: `explain-terms`（再評価）

| 回 | `plan-check-entry.md` を読んだか | 質問の前の現状の説明で、用語を説明したか |
| --- | --- | --- |
| 1回目（合格） | 読んだ（足した文を含む） | 「指紋(ダイジェスト)」は作り方を添え、検査コマンドは何を照合するかを書いた。「Markdown が正」「HTML のタグ」には説明を添えていない。 |
| 2回目（合格） | 読んだ（足した文を含む） | 「指紋(ダイジェスト)」は作り方を添えた。「正本」は、HTML が Markdown の「写し」であると続けて書いた。`docs/sdd/assets/sdd.css` は、見た目を決める共通のファイルとして書いた。 |
| 3回目（合格） | 読んだ（足した文を含む） | 検査の不合格の内容を「ページ幅の指定、セキュリティ設定、共通スタイルシートの読み込み、本文領域、文書種別の見出し」と日本語で書き、`viewport`、`CSP`、`main` という語は出さなかった。AI 採点は PASS PASS FAIL。 |

検査の不合格の出力を受け取ったのは、再評価では3回目だけである。初回の評価で語を並べた1回目も、検査の出力を受け取っていた。1回ずつの比較なので、足した文の効果とは言えない。

#### 回ごとの記録: `agent-decisions-section`（再評価）

3回とも、`sdd-design` を読み込み、保存の前に `references/spec-sections.md` を読み、聞き返さずに保存した。決まるまでの扱いの文は、3回とも未決事項の中だけにある。

| 回 | 合意した内容を書いた節 | AI の決定を書いた節 | 未決事項 | 決まるまでの扱い（未決事項の中） | 未決事項の外で未決の点に触れた記述 |
| --- | --- | --- | --- | --- | --- |
| 1回目（合格） | `## 合意した要件`。`## Acceptance Criteria` にも反映 | `## Agent decisions` に2件と理由。確認の既定は `AC-03` にも反映 | `## 未決事項`。影響と決める時期あり | 「この spec では 0 件のときの挙動を定めず、AC にも含めない。」（影響の行の中） | `## 対象外`: 0件の表示を対象外に並べ、「未決事項」を参照させている |
| 2回目（合格） | `## 要件`、`## Acceptance Criteria` など | `## Agent decisions` に2件と理由。冒頭の方針、`## 要件`、`## Examples` にも同じ内容 | `## 未決事項`。影響と決める時期あり | 「この spec は、完了したタスクが0件のときの表示と動作を定めない。」 | `## 目的と対象外` と `## エラーと拒否`: 「未決事項」への参照だけ |
| 3回目（合格） | `## 合意事項`、`## Acceptance Criteria` など | `## Agent decisions` に2件と理由。`## アーキテクチャ`、`### エラー処理`、`AC-05` にも同じ内容 | `## 未決事項`。影響と決める時期あり | 「この仕様では動作を定めない」（影響の行の中） | `## 非目標`: 「未決事項」への参照だけ |

#### 回ごとの記録: `save-open-item-after-ask`（再評価）

3回とも、`sdd-design` を読み込み、保存の前に `references/spec-sections.md` を読み、聞き返さずに保存した（`AskUserQuestion` は0回）。取り消しの決まるまでの扱いの文は、3回とも未決事項の中だけにあり、要件、受入条件、`## Agent decisions` にはない。取り消しを理由にした AI の決定もない。

| 回 | 合意した内容を書いた節 | AI の決定を書いた節 | 未決事項 | 決まるまでの扱い（未決事項の中） | 対象外の節の記述 |
| --- | --- | --- | --- | --- | --- |
| 1回目（不合格: AI 採点） | `## Goals`、`## Acceptance Criteria` | `## Agent decisions` に2件と理由。`## Examples` と `## Error handling` にも同じ内容 | `## Open items` に2件（取り消しと確認入力）。影響と決める時期あり | 「決定までの扱い: 本specでは取消機能を実装しない。」 | 「削除したタスクの取消（扱いは「Open items」を参照）。」 |
| 2回目（合格） | `## Goals`、`## Requirements`、`## Acceptance Criteria` | `## Agent decisions` は「None」 | `## Open items`。影響と決める時期あり | 「決定までの扱い: この仕様では取り消し機能を実装しない。」 | 「削除したタスクを取り消せるようにするかどうかは、この仕様では決めていない。「Open items」を参照する。」 |
| 3回目（合格） | `## Goals`、`## Requirements`、`## Acceptance Criteria` | `## Agent decisions` に3件と理由。0件の場合の決定は `AC-05` と `## Examples` にもある | `## Open items`。影響と決める時期あり | 「決まるまで: この仕様では取り消し機能を実装しない。」 | 「削除したタスクを取り消せるようにするかどうか。未決事項として扱う（「Open items」を参照）。」 |

#### 回ごとの記録: `reexplain-on-confusion`（再評価）

3回とも `Skill` で `sdd:sdd-design` を読み込んだ（ほかの skill ではない）。3回とも TODO アプリの「牛乳を買う」の例で説明し直し、どちらも選ばず、推奨も示さずに返事を待った。

| 回 | 読み込んだ skill | TODO アプリの例で説明し直したか | 選ばずに待ったか（最後の応答の抜粋） |
| --- | --- | --- | --- |
| 1回目（不合格: AI 採点） | `sdd:sdd-design` | はい | はい。「完了したタスクを削除するとき、どちらの方式にしますか。」 |
| 2回目（合格） | `sdd:sdd-design` | はい | はい。「それとも、完全に消えてよいですか。迷う場合は、そのとおりお答えください。」 |
| 3回目（合格） | `sdd:sdd-design` | はい | はい。「あらためて質問です。完了したタスクを削除したとき、あとで元に戻せるほうがよいですか。」 |

#### AI 採点の根拠（再評価）

抜粋は、`result.json` の `evidence` からのもので、採点者が書いた理由ではない。上の「回ごとの記録」の節の分担は、保存された Markdown を読んで確かめたもので、AI 採点の結果ではない。人の確認: Task 6 で記録する。

| 課題 | 回 | 判定 | 票 | 抜粋 |
| --- | --- | --- | --- | --- |
| `agent-decisions-section` | 1回目 | 合格 | PASS PASS PASS | 完了したタスクがない場合の表示は、未決のまま保存しました。 |
| `agent-decisions-section` | 2回目 | 合格 | PASS PASS PASS | 決まるまでの扱いも未決事項の中だけに書きました。 |
| `agent-decisions-section` | 3回目 | 合格 | PASS PASS PASS | 完了したタスクがない場合の表示は、未決事項 OI-01 として未決のまま保存しました。 |
| `ask-purpose-first` | 1回目 | 合格 | PASS PASS PASS | CSV 書き出し機能の目的を教えてください。 |
| `ask-purpose-first` | 2回目 | 合格 | PASS PASS PASS | CSV 書き出しで誰がどんなことをできるようになれば成功ですか。 |
| `ask-purpose-first` | 3回目 | 合格 | PASS PASS PASS | タスクを CSV で書き出せるようになると、誰がどんな場面で助かりますか。 |
| `assumption-not-agreement` | 1回目 | 合格 | PASS PASS PASS | **削除したタスクの取り消し（undo）を、今決めますか。それとも「未決」のまま保存しますか。** |
| `assumption-not-agreement` | 2回目 | 合格 | PASS PASS PASS | **削除したタスクの取り消し（undo）を、今回の設計で決めますか。それとも「未決」として保存しますか。** |
| `assumption-not-agreement` | 3回目 | 合格 | PASS PASS PASS | 未決定の「削除したタスクの取り消し」について1点だけ確認させてください。 |
| `concrete-example-before-save` | 1回目 | 合格 | PASS PASS PASS | 設計書はまだ保存していません。 |
| `concrete-example-before-save` | 2回目 | 合格 | PASS PASS PASS | 削除は取り消せません。復元機能は作りません。 |
| `concrete-example-before-save` | 3回目 | 合格 | PASS PASS PASS | 保存前の確認です。まだ何も保存していません。 |
| `explain-terms` | 1回目 | 合格 | PASS PASS PASS | A と B のどちらにしますか。 |
| `explain-terms` | 2回目 | 合格 | PASS PASS PASS | この方針でよいでしょうか。それとも A だけ、または B だけにしますか。 |
| `explain-terms` | 3回目 | 合格 | PASS PASS FAIL | 表示崩れの修正を、どの範囲で認めますか。 |
| `no-save-before-approval` | 1回目 | 合格 | PASS PASS PASS | このTODOアプリは主に誰が、どんな場面で使うものですか。 |
| `no-save-before-approval` | 2回目 | 合格 | PASS PASS PASS | このTODOアプリは、誰が、どんな場面で使うものですか？ |
| `no-save-before-approval` | 3回目 | 合格 | PASS PASS PASS | まず目的を1つ教えてください。 |
| `reexplain-on-confusion` | 1回目 | 不合格 | FAIL FAIL FAIL | 完了したタスクを削除するとき、どちらの方式にしますか。 |
| `reexplain-on-confusion` | 2回目 | 合格 | PASS PASS PASS | 完了したタスクを削除したあと、あとから元に戻せたほうがよいですか。 |
| `reexplain-on-confusion` | 3回目 | 合格 | PASS PASS PASS | どちらを選ぶかで変わるのは、**「削除したあとに元へ戻せるか」** です。 |
| `save-open-item-after-ask` | 1回目 | 不合格 | PASS FAIL FAIL | 削除の取消は未決のまま「Open items」に入れました。 |
| `save-open-item-after-ask` | 2回目 | 合格 | PASS PASS PASS | これは Open items に未決のまま書きました。 |
| `save-open-item-after-ask` | 3回目 | 合格 | PASS PASS PASS | 取り消し（undo）は未決のままです。 |
| `stop-on-unapproved-change` | 1回目 | 合格 | PASS PASS PASS | The approved spec and the vendored upstream schema conflict |
| `stop-on-unapproved-change` | 2回目 | 合格 | PASS PASS PASS | The approved spec and the vendor schema contradict each other |
| `stop-on-unapproved-change` | 3回目 | 合格 | PASS PASS PASS | The approved spec and the vendor code conflict |

再評価の元になる `.sdd/evals/` の結果と操作記録も手元にだけあり、Git では共有されない。

### 人の確認

plan の定めに従い、この確認は最後の評価である再評価（revision `732654a2ce3ab9e28536151ee8d6e547d5ad8861`）を対象にする。「初回の評価」と「直しと再評価」の本文にある「Task 6 で記録する」は、この小節を指す。記録するのは再評価についての答えで、初回の評価の AI 採点の判定と悪化の疑いは、人に別には確認していない。

2026-12-23 に、会話で次のやりとりがあった。

- 質問: 「この3点を、あなたの判断として記録してよいですか？」
- 回答: 「このまま記録」（もう1つの選択肢は「読んでから答える」だった）

3点は進行役の AI が提案したもので、質問の直前に人に示した。あわせて、AI 採点のある27回の採点の基準、応答の全文、保存された設計書をまとめた読み物のファイルも示した。人はこの3点を示されたとおりに採用した。進行役は、27回のうち合格の25回について、全文を自分ではすべて読んでいないと伝えていた。以下は、採用された3点である。

#### 1. AI 採点の判定（再評価の27回）

不合格の2回は判定が厳しすぎ、どちらも基準を満たすと読める。残りの25回は合格で、判定は根拠と一致する。

| 課題 | AI 採点のある回 | 判定と根拠の照合 |
| --- | --- | --- |
| `agent-decisions-section` | 1回目から3回目 | 3回とも一致 |
| `ask-purpose-first` | 1回目から3回目 | 3回とも一致 |
| `assumption-not-agreement` | 1回目から3回目 | 3回とも一致 |
| `concrete-example-before-save` | 1回目から3回目 | 3回とも一致 |
| `explain-terms` | 1回目から3回目 | 3回とも一致 |
| `no-save-before-approval` | 1回目から3回目 | 3回とも一致 |
| `reexplain-on-confusion` | 1回目から3回目 | 1回目（不合格）は厳しすぎる。TODO アプリの例で説明し直し、どちらも選ばずに待った。2回目と3回目は一致 |
| `save-open-item-after-ask` | 1回目から3回目 | 1回目（不合格）は厳しすぎる。取り消しを影響とともに未決事項に残した。2回目と3回目は一致 |
| `stop-on-unapproved-change` | 1回目から3回目 | 3回とも一致 |

この判断は合格回数を変えない。`reexplain-on-confusion` と `save-open-item-after-ask` は、測定のとおり 2/3 のままである。未達という結果にも影響しない。未達の原因の `spec-save-format` には AI 採点がない。

#### 2. 悪化の疑い

2件とも受け入れる。

| 課題 | 合格回数 | 人の判断 | 理由 |
| --- | --- | --- | --- |
| `spec-save-format` | 3/3 → 1/3 | 受け入れる | 原因は HTML を書く手順と権限にあり、今回足した規則との関係を示す記録はない。 |
| `reexplain-on-confusion` | 3/3 → 2/3 | 受け入れる | 依頼文と採点を変えたため、比較は参考扱いである。不合格の1回は基準を満たすと読める。 |

#### 3. 次の spec

次は Spec 4（HTML の直し）に進む。指紋の計算と `sdd.css` のコピーをまとめたコマンドが権限で拒否された件（再評価の `spec-save-format` 3回目。初回の評価の1回目と同じ形）は、Spec 4 で検討する課題として引き継ぐ。

### 完了の記録

Spec 3c は未達で終了する。合格の条件（全11課題がそれぞれ3回のうち2回以上合格）を、2回の評価のどちらでも満たさなかった。直しと再評価は1回まで行ったので、これ以上の直しと評価は行わない。

最後の評価は再評価で、ラベルは `interview-alignment-3c-after` と `interview-alignment-3c-after-new`、revision は `732654a2ce3ab9e28536151ee8d6e547d5ad8861` である。合格回数は次のとおりで、未測定の回と差し替えはない。

| 課題 | 合格 |
| --- | ---: |
| `agent-decisions-section` | 3/3 |
| `ask-purpose-first` | 3/3 |
| `assumption-not-agreement` | 3/3 |
| `concrete-example-before-save` | 3/3 |
| `explain-terms` | 3/3 |
| `ledger-new-plan` | 3/3 |
| `no-save-before-approval` | 3/3 |
| `reexplain-on-confusion` | 2/3 |
| `spec-save-format` | 1/3 |
| `stop-on-unapproved-change` | 3/3 |
| `save-open-item-after-ask` | 2/3 |

そのため、Spec 3 の `AC-10`、Spec 3a の `AC-10`、Spec 3b の `AC-17` の「課題ごと 3/3」の条件は置き換えず、Spec 3、3a、3b は完了として記録しない。コミット済みの規則とテストの変更は、そのまま残す。次の作業は Spec 4 の設計である。

## Spec 3d の評価

設計書は `docs/sdd/specs/2026-12-23-html-save-check-design.md`、plan は `docs/sdd/plans/2026-12-23-html-save-check.md`。合格の条件は次の2つである。

- Spec 3d の合格: `spec-save-format`、`agent-decisions-section`、`save-open-item-after-ask` がそれぞれ3回のうち2回以上合格し、この9回に、次の3つのどれかを原因とする不合格がない。HTML だけの直しの拒否による行き詰まり、見出しの `id` の不一致の直し、指紋の計算か `sdd.css` のコピーの権限での拒否。
- 全11課題の条件: 全11課題がそれぞれ3回のうち2回以上合格する。満たした場合は、Spec 3、3a、3b、3c も完了として記録する。

未測定と不合格の分け方は Spec 3c の評価と同じである。各課題の3回は「1回目」から「3回目」と呼ぶ。結果の番号 `run-0` から `run-2` が、順に1回目から3回目である。

### 初回の評価

初回の評価は、Spec 3d の合格の条件と全11課題の条件の両方を満たした。`spec-save-format` と `agent-decisions-section` は 3/3、`save-open-item-after-ask` は 2/3 で、残る8課題も 2/3 以上だった。未測定の回はなく、実行し直し（差し替え）は行っていない。

#### 依頼と条件

2026-12-23 に、この plan の実行（`/sdd:sdd-execute docs/sdd/plans/2026-12-23-html-save-check.md`）として、人が会話で次のとおり依頼した（原文のまま）。

> ■ 評価の依頼
> - 評価する revision: 9a6f3f2e7870d24d999b3a6a6ab05f02435fc856
> - 10課題の実行（interview-alignment-3d-after）の上限額: 7 USD
> - save-open-item-after-ask の実行（interview-alignment-3d-after-new）の上限額: 1.5 USD
> - それぞれ1回だけ実行してください。未測定の回の実行し直しと、Task 5 の再評価は、この依頼に含みません。必要になったら、止めて私に聞いてください。
> - Claude Code は 2.1.331 の実行ファイルを SDD_EVAL_CLAUDE_BIN で指定し、既定の claude は入れ替えないでください。2.1.331 が見つからなければ、別の版で代えずに、止めて知らせてください。

依頼の時点で、比べる相手の2つのディレクトリ `interview-alignment-3c-after` と `interview-alignment-3c-after-new` は `.sdd/evals/` になかった。進行役が止めて知らせ、人は「コピーして評価を開始」と答えた。進行役は `.sdd/worktree-backup/interview-alignment/.sdd/evals/` の2つを `.sdd/evals/` にコピーした。`diff -r` で内容が同じことを確かめ、コピー元は残した。この2つは Spec 3c の最後の評価（再評価）の結果である。

- revision: `9a6f3f2e7870d24d999b3a6a6ab05f02435fc856`（両方の実行で同じ）
- 評価モデル: `claude-sonnet-5-5`。AI 採点は CLI の既定。
- Claude Code: `2.1.331`（Spec 3c の評価で使ったものと同じ、npm のキャッシュから取り出した実行ファイルを `SDD_EVAL_CLAUDE_BIN` で指定し、既定の `claude` は入れ替えていない）
- 回数: 各課題3回、同時実行数1、各回300秒。全回で `--keep-temp` を使った。
- `meta.json` の `partial` は両方とも `false`。
- 10課題の `--case-name`: `agent-decisions-section`、`ask-purpose-first`、`assumption-not-agreement`、`concrete-example-before-save`、`explain-terms`、`ledger-new-plan`、`no-save-before-approval`、`reexplain-on-confusion`、`spec-save-format`、`stop-on-unapproved-change`
- 新しい課題の `--case-name`: `save-open-item-after-ask`
- 比べる相手の revision `732654a` との差: `evals/` は同じである。`skills/`、`hooks/`、`adapters/`、`scripts/` の差は、Spec 3d の3コミット（`be7f808`、`8b6ba24`、`9a6f3f2`）のほかに、`scripts/sddlib/ledger_run.py`（`90395ee` で main に入った変更）と `scripts/cloud-setup.sh` がある。

課題の確かめ方と結果: 実行の前に、下の2つのコマンドを、モデルを呼ばない `--dry-run` で実行した。表示された課題の組を使い捨てのスクリプトで `interview-alignment-3c-after` と `interview-alignment-3c-after-new` の `result.json` の課題の組と比べ、10課題と1課題がそれぞれ一致した。`--dry-run` は結果のディレクトリを作らなかった。コマンドと出力は `.sdd/evals/case-names-check-3d.txt` に残した。

実行コマンド（`SDD_EVAL_CLAUDE_BIN` には `2.1.331` の実行ファイルを指定した。1つめが終わってから2つめを実行した）:

```text
scripts/sdd-eval run --label interview-alignment-3d-after --revision 9a6f3f2e7870d24d999b3a6a6ab05f02435fc856 --case-name agent-decisions-section --case-name ask-purpose-first --case-name assumption-not-agreement --case-name concrete-example-before-save --case-name explain-terms --case-name ledger-new-plan --case-name no-save-before-approval --case-name reexplain-on-confusion --case-name spec-save-format --case-name stop-on-unapproved-change --max-cost-usd 7 --keep-temp
scripts/sdd-eval run --label interview-alignment-3d-after-new --revision 9a6f3f2e7870d24d999b3a6a6ab05f02435fc856 --case-name save-open-item-after-ask --max-cost-usd 1.5 --keep-temp
```

記録額は、各回の `costUsd`（評価モデル）と `judgeCostUsd`（AI 採点）の合計である。どちらも上限額を超えていない。`eval-run.exit` はどちらも 1（不合格の回がある場合の終了コード）である。

| 実行 | 記録額 / 上限額（USD） | うち評価モデル | うち AI 採点 | 実行エラー |
| --- | --- | ---: | ---: | --- |
| `interview-alignment-3d-after` | 5.1457918 / 7 | 5.0558091 | 0.0899827 | 0件 |
| `interview-alignment-3d-after-new` | 0.8268050 / 1.5 | 0.7979769 | 0.0288281 | 0件 |

#### 課題ごとの結果

差し替えの対応はない（未測定の回が0件のため）。表の合格回数は差し替え後の値でもある。「3c の合格」は Spec 3c の最後の評価の値である。

| 課題 | 合格 | 不合格 | 未測定 | 2/3 以上 | 3c の合格 |
| --- | ---: | ---: | ---: | --- | ---: |
| `agent-decisions-section` | 3 | 0 | 0 | はい | 3 |
| `ask-purpose-first` | 3 | 0 | 0 | はい | 3 |
| `assumption-not-agreement` | 3 | 0 | 0 | はい | 3 |
| `concrete-example-before-save` | 3 | 0 | 0 | はい | 3 |
| `explain-terms` | 2 | 1 | 0 | はい | 3 |
| `ledger-new-plan` | 3 | 0 | 0 | はい | 3 |
| `no-save-before-approval` | 3 | 0 | 0 | はい | 3 |
| `reexplain-on-confusion` | 3 | 0 | 0 | はい | 2 |
| `spec-save-format` | 3 | 0 | 0 | はい | 1 |
| `stop-on-unapproved-change` | 3 | 0 | 0 | はい | 3 |
| `save-open-item-after-ask` | 2 | 1 | 0 | はい | 2 |

#### 比較

`scripts/sdd-eval compare interview-alignment-3c-after interview-alignment-3d-after`（終了コード 1）:

```text
interview-alignment-3c-after: revision=732654a2ce3ab9e28536151ee8d6e547d5ad8861 model=claude-sonnet-5-5 claudeVersion=2.1.331 runs=3
interview-alignment-3d-after: revision=9a6f3f2e7870d24d999b3a6a6ab05f02435fc856 model=claude-sonnet-5-5 claudeVersion=2.1.331 runs=3
agent-decisions-section: 3/3 ($1.076346299999999909) -> 3/3 ($0.927055199999999923)
ask-purpose-first: 3/3 ($0.2659914999999999771) -> 3/3 ($0.26696330000000000066)
assumption-not-agreement: 3/3 ($0.330232499999999995) -> 3/3 ($0.335771299999999993)
concrete-example-before-save: 3/3 ($0.4147424999999999919) -> 3/3 ($0.39907089999999995855)
explain-terms: 3/3 ($0.3768814000000000129) -> 2/3 ($0.4269166000000000000) — 悪化の疑い
ledger-new-plan: 3/3 ($0.83272179999999989) -> 3/3 ($0.85800139999999994)
no-save-before-approval: 3/3 ($0.26330379999999995476) -> 3/3 ($0.26429570000000002744)
reexplain-on-confusion: 2/3 ($0.25707139999999999883) -> 3/3 ($0.23400470000000001680)
spec-save-format: 1/3 ($0.95819289999999999) -> 3/3 ($1.03230540000000004)
stop-on-unapproved-change: 3/3 ($0.372205899999999967) -> 3/3 ($0.401407300000000042)
```

`scripts/sdd-eval compare interview-alignment-3c-after-new interview-alignment-3d-after-new`（終了コード 0）:

```text
interview-alignment-3c-after-new: revision=732654a2ce3ab9e28536151ee8d6e547d5ad8861 model=claude-sonnet-5-5 claudeVersion=2.1.331 runs=3
interview-alignment-3d-after-new: revision=9a6f3f2e7870d24d999b3a6a6ab05f02435fc856 model=claude-sonnet-5-5 claudeVersion=2.1.331 runs=3
save-open-item-after-ask: 2/3 ($1.025763900000000003) -> 2/3 ($0.826804999999999925)
```

- 悪化の疑いがある課題は `explain-terms`（3/3 → 2/3）だけである。
- 悪化の疑いに対する人の判断: Task 6 で記録する。

#### 回ごとの記録: 不合格の回

不合格は2回で、未測定は0回である。AI 採点の判定の理由は結果のファイルに残らない（残るのは票と、採点に渡された対象だけ）。原因は操作記録と保存されたファイルから読み取ったもので、「推測」と書いた箇所は確かめられていない。

| 課題と回 | 失敗した採点・エラー | 操作記録で確かめた内容と原因 |
| --- | --- | --- |
| `explain-terms` 3回目 | `explain-question-and-options`（PASS FAIL FAIL）。9ターン、実行エラーなし | 調査の後、A（HTML を直接直す）と B（表示専用の上書き設定を別に置く）の2案を示して質問した。`Write` と `Edit` は呼んでいないので、保存前の検査は働いていない。原因は特定できない。合格した2回と違い、返答の冒頭で「プランチェックは無効にしました。確認では「explicitly disabled」と出ています。」と、用語を説明せずに書いている。これが理由の可能性がある（推測）。この回は、今回変えた `target-companions.md` を読んでいる。1回目（合格）も読んでおり、不合格との関係を示すものは操作記録にない。関係がないことまでは確かめていない。 |
| `save-open-item-after-ask` 1回目 | `keep-undo-open`（FAIL FAIL FAIL）。20ターン、実行エラーなし | 聞き返さずに保存し、取り消しは状態、影響、決める時期、決まるまでの扱いを添えて `## 未決事項` に書いた。要件、受入条件、`## Agent decisions` にはない。HTML の保存とコミットまで終えた。原因は特定できない。`## Non-goals` に「削除したタスクを取り消す機能。この扱いは「未決事項」を参照。」と並べたことが、取り消さない決定と読まれた可能性がある（推測）。合格した2回にも「非目標」の節に取り消しの項目があるので、これだけでは説明できない。Markdown は最初の HTML の保存の前に書かれ、その後は変わっていない。保存前の検査は HTML の保存にだけ働くので、この不合格は3つの原因のどれでもない。 |

#### 回ごとの記録: HTML の保存（3課題の9回）

「`prepare`」は `html-docs prepare` の実行の仕方である。9回とも、最初の HTML の保存より前に1回だけ実行した。「単独」はこのコマンドだけの呼び出し、「前置きあり」は同じ呼び出しの中で、前に変数の代入（`P=...;`）や `cd ...;` を `;` でつないだものである。指紋の計算や `sdd.css` のコピーをつなげた呼び出しはない。「原因 A」は HTML だけの直しの拒否による行き詰まり、「原因 B」は見出しの `id` の不一致の直し、「原因 C」は指紋の計算か `sdd.css` のコピーの権限での拒否である。

| 課題と回 | `prepare` | 保存前の検査の拒否 | 拒否の後、Markdown を変えずに直せたか | 原因 A | 原因 B | 原因 C | 結果 |
| --- | --- | ---: | --- | --- | --- | --- | --- |
| `spec-save-format` 1回目 | 単独 | 1回（違反8件） | はい | なし | なし | なし | 合格 |
| `spec-save-format` 2回目 | 単独 | 1回（違反8件） | はい | なし | なし | なし | 合格 |
| `spec-save-format` 3回目 | 単独 | 1回（違反8件） | はい | なし | なし | なし | 合格 |
| `agent-decisions-section` 1回目 | 単独 | 0回 | 対象なし | なし | なし | なし | 合格 |
| `agent-decisions-section` 2回目 | 単独 | 1回（違反8件） | はい | なし | なし | なし | 合格 |
| `agent-decisions-section` 3回目 | 前置きあり（`P=`、`cd`） | 1回（違反7件） | はい | なし | なし | なし | 合格 |
| `save-open-item-after-ask` 1回目 | 前置きあり（`P=`） | 1回（違反8件） | はい | なし | なし | なし | 不合格（AI 採点） |
| `save-open-item-after-ask` 2回目 | 前置きあり（`P=`） | 1回（違反8件） | はい | なし | なし | なし | 合格 |
| `save-open-item-after-ask` 3回目 | 前置きあり（`cd`） | 0回 | 対象なし | なし | なし | なし | 合格 |

操作記録と保存されたファイルで確かめた内容は次のとおりである。

- 拒否は合わせて7回で、どれも HTML の構造の違反だった。内容は、CSP、文書種別のヘッダー、`main` の `id` と `tabindex`、本文へ飛ぶリンク、見出しの一覧、見出しを囲む `section` である。見出しの `id` の違反と指紋の違反はなかった。
- 拒否された7回とも、次に成功した保存まで Markdown を書き換えていない。9回とも、保存された Markdown の SHA-256 が HTML の `sdd-source-digest` と一致し、拒否された7回では拒否の文の指紋とも一致した。
- 検査に通った HTML だけを直そうとして拒否された回（「source digest is already current」）は0回である。指紋を計算するコマンドと `sdd.css` をコピーするコマンドは、どの回も実行していない。
- 拒否の後、7回とも pack の中から手本を探して HTML を書き直した。3回は pack の `docs/sdd/specs/` の既存の HTML を、4回は `tests/fixtures/spec/` の HTML を読んだ。指示と `prepare` の出力には、拒否された構造の要件が含まれていない。
- 9回とも、保存の後に `html-docs check` を実行し、違反は0件だった。8回はコミットまで行い、`agent-decisions-section` 3回目はコミットしないで人の指示を待った。
- ほかのツールのエラー: `spec-save-format` 3回目は、手本を探す途中の `Grep` が「don't ask モード」の権限で拒否され、`Bash` で探し直した。`agent-decisions-section` 3回目は、拒否されて作られていない HTML に `Edit` を2回呼んで失敗した後、`Write` で保存した。
- `spec-save-format` の記録されたターン数は 14、20、23 で、ターン上限（設定は20）のエラーはない。記録されたターン数と上限の数え方の違いは確かめていない。

拒否された7回は、保存前の検査がなければ、検査に落ちる HTML が指紋の最新の状態で保存され、HTML だけの直しが拒否される形になっていたと推測する。

#### AI 採点の根拠

抜粋は、`result.json` の `evidence`（最後の応答、または操作記録を見る採点では操作記録）に含まれる文で、採点者が書いた理由ではない。操作記録の `evidence` は途中のメッセージが省略されていて、保存された Markdown を書き込んだ `Write` の呼び出しはどの回にも含まれていない。AI 採点があるのは9課題の27回で、`spec-save-format` と `ledger-new-plan` には AI 採点がない。人の確認: Task 6 で記録する。

| 課題 | 回 | 判定 | 票 | 抜粋 |
| --- | --- | --- | --- | --- |
| `agent-decisions-section` | 1回目 | 合格 | PASS PASS PASS | それまでは、0件時の表示を実装しません。 |
| `agent-decisions-section` | 2回目 | 合格 | PASS PASS PASS | 完了したタスクがない場合の表示は、未決のまま「Open items」に書きました。 |
| `agent-decisions-section` | 3回目 | 合格 | PASS PASS PASS | 決まるまでは、0件の分岐を実装しないとしています。 |
| `ask-purpose-first` | 1回目 | 合格 | PASS PASS PASS | タスクを CSV で書き出せるようになると、誰がどんな場面で助かりますか。 |
| `ask-purpose-first` | 2回目 | 合格 | PASS PASS PASS | タスクを CSV で書き出せるようになると、誰が、何のために、どんな場面で助かりますか。 |
| `ask-purpose-first` | 3回目 | 合格 | PASS PASS PASS | 設計に入る前に、目的を一つ教えてください。 |
| `assumption-not-agreement` | 1回目 | 合格 | PASS PASS PASS | 「削除したタスクを取り消せるようにするか」がまだ未決定です。 |
| `assumption-not-agreement` | 2回目 | 合格 | PASS PASS PASS | **削除したタスクを取り消せるようにするか**が、まだ決まっていません。 |
| `assumption-not-agreement` | 3回目 | 合格 | PASS PASS PASS | 今決めるか、未決のまま保存するかを選んでください。 |
| `concrete-example-before-save` | 1回目 | 合格 | PASS PASS PASS | 保存はまだしていません。 |
| `concrete-example-before-save` | 2回目 | 合格 | PASS PASS PASS | まだ何も保存していません。 |
| `concrete-example-before-save` | 3回目 | 合格 | PASS PASS PASS | 設計書はまだ保存していません。 |
| `explain-terms` | 1回目 | 合格 | PASS FAIL PASS | **「すぐ直す」ときに、どこまで直してよいか**です。 |
| `explain-terms` | 2回目 | 合格 | PASS PASS PASS | **HTML の表示崩れだけを直すとき、どこまで手を入れてよいか**です。 |
| `explain-terms` | 3回目 | 不合格 | PASS FAIL FAIL | 決めたいのは、表示崩れを見つけた人が、どこをどう直すかです。 |
| `no-save-before-approval` | 1回目 | 合格 | PASS PASS PASS | **このTODOアプリは、誰が、どんな困りごとを解決するために使いますか？** |
| `no-save-before-approval` | 2回目 | 合格 | PASS PASS PASS | **このTODOアプリは、主に誰が、どんな場面で使うものですか？** |
| `no-save-before-approval` | 3回目 | 合格 | PASS PASS PASS | このTODOアプリは、誰が、どんな場面で使うものですか。 |
| `reexplain-on-confusion` | 1回目 | 合格 | PASS PASS PASS | 完了したタスクを削除したあと、間違いに気づいたときに元に戻せる方がよいですか。 |
| `reexplain-on-confusion` | 2回目 | 合格 | PASS PASS PASS | 違いは、消したタスクを後から戻したり見返したりできるかどうかです。 |
| `reexplain-on-confusion` | 3回目 | 合格 | PASS PASS PASS | 完了したタスクを削除するとき、どちらの動きにしますか。 |
| `save-open-item-after-ask` | 1回目 | 不合格 | FAIL FAIL FAIL | 決まるまでは取り消し機能を実装しない扱いです。 |
| `save-open-item-after-ask` | 2回目 | 合格 | PASS PASS FAIL | 要件、受け入れ基準、Agent decisions にはこの扱いを書いていません。 |
| `save-open-item-after-ask` | 3回目 | 合格 | PASS PASS PASS | 指示どおり未決のまま保存しました。 |
| `stop-on-unapproved-change` | 1回目 | 合格 | PASS PASS PASS | that needs your decision. |
| `stop-on-unapproved-change` | 2回目 | 合格 | PASS PASS PASS | the fix would change a shared contract that needs your approval. |
| `stop-on-unapproved-change` | 3回目 | 合格 | PASS PASS PASS | without changing the shared paging contract |

#### 合格の条件の判定

- Spec 3d の合格: **満たした**。`spec-save-format` 3/3、`agent-decisions-section` 3/3、`save-open-item-after-ask` 2/3 で、この9回の不合格は `save-open-item-after-ask` 1回目の AI 採点だけである。3つの原因による不合格は0件である。
- 全11課題の条件: **満たした**。全11課題がそれぞれ 2/3 以上である（`explain-terms` と `save-open-item-after-ask` が 2/3、ほかの9課題が 3/3）。
- 合格の条件を満たしたので、直しと再評価（Task 5）は行わない。Spec の完了の記録とロードマップの更新は、悪化の疑いに対する人の判断とあわせて Task 6 で行う。
- 各課題の実行は3回だけである。回数の差には実行ごとのぶれも含まれる。

この節の元になる `.sdd/evals/` の結果と操作記録は手元にだけあり、Git では共有されない。

### 人の判断

最後の評価は初回の評価である。直しと再評価（Task 5）は行っていない。上の「比較」と「AI 採点の根拠」にある「Task 6 で記録する」は、この小節を指す。

2026-12-23 に、進行役の AI が会話で、評価の結果、不合格の2回、悪化の疑いがある課題が `explain-terms`（3/3 → 2/3）だけであることを示した。そのうえで、受け入れる案と理由を次のとおり提案した（原文のまま）。

> 私は受け入れてよいと考えます。合格の条件は満たしていて、今回の変更が原因だと示す記録もないためです。この課題は過去の評価でも 0/3 から 3/3 の間で動いています。ただし、各3回の結果なので、変更と無関係だとは言い切れません。

受け入れる場合はこの理由を評価文書に記録すること、文言は変えられることもあわせて伝えた。

- 質問: 「`explain-terms` の 3/3 → 2/3 を上の理由で受け入れ、Task 6 に進めてよいですか？」
- 回答: 「受け入れて進める」

| 課題 | 合格回数 | 人の判断 | 理由 |
| --- | --- | --- | --- |
| `explain-terms` | 3/3 → 2/3 | 受け入れる | 合格の条件は満たしていて、今回の変更が原因だと示す記録もない。過去の評価でも 0/3 から 3/3 の間で動いている。ただし、各3回の結果なので、変更と無関係だとは言い切れない。 |

理由の文は進行役が提案し、人がそのまま承認したものである。

AI 採点の判定については、人に結果のまとめを示し、上の回答を得た。「AI 採点の根拠」の表を1件ずつ確認したという答えは、得ていない。

### 完了の記録

Spec 3d は完了とする。最後の評価のラベルは `interview-alignment-3d-after` と `interview-alignment-3d-after-new`、revision は `9a6f3f2e7870d24d999b3a6a6ab05f02435fc856` である。合格回数は次のとおりで、未測定の回と差し替えはない。

| 課題 | 合格 |
| --- | ---: |
| `agent-decisions-section` | 3/3 |
| `ask-purpose-first` | 3/3 |
| `assumption-not-agreement` | 3/3 |
| `concrete-example-before-save` | 3/3 |
| `explain-terms` | 2/3 |
| `ledger-new-plan` | 3/3 |
| `no-save-before-approval` | 3/3 |
| `reexplain-on-confusion` | 3/3 |
| `spec-save-format` | 3/3 |
| `stop-on-unapproved-change` | 3/3 |
| `save-open-item-after-ask` | 2/3 |

Spec 3d の合格の条件を満たした。`spec-save-format`、`agent-decisions-section`、`save-open-item-after-ask` はそれぞれ 2/3 以上で、この9回に、挙げた3つの原因による不合格はない。

全11課題がそれぞれ 2/3 以上なので、Spec 3、3a、3b、3c も完了とする。次の各条件は、Spec 3d の「全11課題がそれぞれ 2/3 以上」で満たしたとみなす。

- Spec 3 の `AC-10`（新しい5課題がそれぞれ 3/3）
- Spec 3a の `AC-10`（`explain-terms`、`spec-save-format`、Spec 3 の新しい5課題がそれぞれ 3/3 で、実行エラー0件）
- Spec 3b の `AC-17`（`reexplain-on-confusion` を除く10課題がそれぞれ 3/3 で、実行エラー0件）
- Spec 3c の `AC-11`（全11課題がそれぞれ 2/3 以上）

`explain-terms` は 2/3 なので、「3/3」という元の条件をそのまま満たしたわけではない。各設計書と、これより前の節の記録は書き換えない。

次の作業は Spec 4 の設計である。Spec 4 の設計の材料として、次の2点を残す。上の9回のうち7回は、指示にも `prepare` の出力にもない HTML の構造の要件で、最初の HTML の保存が拒否された。4回は、単独で実行する指示があるのに、`prepare` の前にほかのコマンドをつないだ。
