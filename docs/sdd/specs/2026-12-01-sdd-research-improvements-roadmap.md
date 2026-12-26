# 調査をもとに SDD を改良するロードマップ

## 目的と完了条件

SDD の改良の効果を測れるようにしたうえで、設計面談の認識のずれ、文書を読む負担、実行の信頼性を改善する。Superpowers、mattpocock/skills、pstack、Anthropic と OpenAI の記事を参考にする。

全体の完了条件は次のとおり。

- Spec 2 から Spec 8（見送った Spec 5 を除く）の各変更に、固定した課題を変更前後で実行した結果が残る。比較は Claude Code で行う。
- 結果の悪化を受け入れる場合は、人の承認と理由が残る。
- 先行修正と、見送った Spec 5 を除く各 Spec が、それぞれの完了の目安を満たす。

振る舞いの eval（以下 eval）は、決めた課題を実際の AI に実行させ、事前に決めた基準で採点するテストを指す。

## 守る条件

- Markdown を正式版とし、HTML との対を維持する。
- eval は頼まれたときだけ手元で実行する。
- 「Task ごとの subagent 必須」と「自動レビューなし」の方針は見直してよい。実際に変えるかは Spec 6 で決めた（Claude Code だけ変える）。
- OpenCode と Cursor の既存の動作は壊さない。
- 承認済みの旧 spec と旧 plan は書き換えない。内容を置き換える場合は、新しい spec で置き換える範囲を示す。

## 開始時に確認した事実

2026-12-01 の時点の記録である。以下の問題は、その後の先行修正と各 Spec で扱った。今の状態は「先行修正と Spec の分割」の各項目に書く。

- `sdd-execute` は、`.sdd/progress.md` がどの plan の記録かを確かめない。前の plan の完了行、`Branch baseline`、`Worktree` が次の plan に引き継がれる指示になっている（指示とコードで確認し、実行しての再現はしていない）。
- `skills/sdd-design/SKILL.md` は約 25,800 文字ある。Claude Code は会話の圧縮後、各 skill の先頭 5,000 token までを再添付する。文字数からの概算では、末尾の保存と承認の手順が範囲外になる可能性がある。
- 自動テストはスクリプトと adapter が中心で、skill の振る舞いは `docs/evaluations/` の手動の試用で確認している。確認に使った Claude Code 2.1.330 には `claude plugin eval` がある。
- HTML の標準の規則は要約、省略、追加、並べ替えを禁じる。自由に構成する `semantic-v1` 方式はあるが、使っている文書は1件である。
- HTML の digest が最新の場合、検査に失敗した HTML でも、hook は HTML だけの修正を拒否する（このロードマップの保存時に確認）。

参考にした主な資料は次のとおり。

- [Superpowers release notes](https://github.com/obra/superpowers/blob/main/RELEASE-NOTES.md)
- [mattpocock/skills](https://github.com/mattpocock/skills/blob/main/README.md)
- [pstack](https://github.com/cursor/plugins/blob/main/pstack/README.md)
- [Anthropic: Harness design for long-running apps](https://www.anthropic.com/engineering/harness-design-long-running-apps)
- [Anthropic: Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- [OpenAI: Harness engineering](https://openai.com/index/harness-engineering/)
- [OpenAI: Eval skills](https://developers.openai.com/blog/eval-skills)
- [Claude Code: skills](https://code.claude.com/docs/en/skills)
- [Claude Code: hooks](https://code.claude.com/docs/en/hooks)
- [Claude Code: goal](https://code.claude.com/docs/en/goal)
- [OpenCode v2.2.1 release](https://github.com/anomalyco/opencode/releases/tag/v2.2.1)

## 先行修正と Spec の分割

先行修正は小さな変更として扱い、spec と plan は作らない。先行修正、Spec 1、Spec 2 は実装済み。Spec 3、3a、3b、3c、3d は完了した。Spec 3 から 3c の合格の条件は、Spec 3d の評価で全11課題がそれぞれ 2/3 以上だったことで満たしたとみなす。Spec 4 と Spec 4a は完了した。Spec 4 の合格の条件は、Spec 4a で AI 採点の対象を操作記録から保存された設計書に変えた後の再評価で満たした。Spec 5 は見送る。Spec 6 は完了した。人が選んだ、普段はメインが実装する方式と、別の AI による確認を、Claude Code の `sdd-execute` に反映した。Spec 7 は完了した。Superpowers 7.1.0 までの差分から、必要な修正を取り込んだ。Spec 8 は完了した。失敗を振り返る手順を追加し、記録にある失敗1件を eval の課題にした。その課題を使い、完成後の確認の見落としも直した。

### 先行修正 — 実行台帳を plan ごとに分ける

- 目的と範囲: 前の plan の実行記録が、別の plan の実行に混ざらないようにする。
- 完了の目安: 別の plan の記録があっても Task が飛ばない。
- 進め方: このロードマップの承認後、チャットで短い設計を示し、承認を得てから実装する。
- 状態: 承認を得て実装し、`sdd-improvements` ブランチにコミット済み。

### Spec 1 — eval の土台

- 目的と範囲: 固定した課題、採点、変更前後の比較、費用の上限を定める。
- 完了の目安: 現状の結果が比較の基準として残る。
- 状態: [Spec 1 の設計書](2026-12-02-eval-foundation-design.md)を作成し、承認済み。実装し、基準の結果を [eval の手順](../../evaluations/eval-foundation.md)に記録済み。

### Spec 2 — skill の短縮と再構成

- 目的と範囲: `sdd-design` を中心に、重複を減らし、詳細を参照ファイルへ移す。規則は変えない。
- 完了の目安: 会話が圧縮されても保存と承認の手順が残り、Spec 1 の課題で結果が悪化しない。
- 状態: [Spec 2 の設計書](2026-12-02-skill-restructure-design.md)を作成し、承認済み。実装し、比較結果を [Spec 2 の評価](../../evaluations/skill-restructure.md)に記録済み。

### Spec 3 — 認識のずれ対策と設計面談の改善

- 目的と範囲: 「合意と出来上がりが違う」「AI の仮定が混ざる」「用語や説明が分からない」の3種類のずれを減らす。目的を先に聞き、不要な質問を減らす。
- 完了の目安: 3種類のずれを扱う課題に合格する。
- 状態: [Spec 3 の設計書](2026-12-03-interview-alignment-design.md)を作成し、承認済み。[Spec 3 の plan](../plans/2026-12-03-interview-alignment.md)を作成済み。基準の評価は25/30回合格で、新規5課題のうち `explain-terms` が 0/3。Spec 3a の再評価でも新規5課題がすべて3/3にはならなかった。[Spec 3d の評価](../../evaluations/interview-alignment.md#spec-3d-の評価)で全11課題がそれぞれ 2/3 以上だったことで、合格の条件を満たしたとみなし、完了。

### Spec 3a — 設計面談の調査と保存確認の見直し

- 目的と範囲: Spec 3 の評価で残った問題を扱う。最初の質問までの調査を絞り、判断に必要な用語だけを平易に説明する方法と、明示済みの保存承認を引き継ぐ方法を検討する。保存の承認がない場合の保護は維持する。
- 完了の目安: 目的が示された依頼に対し、調査だけで止まらず、判断に必要な質問を平易に出せる。明示済みの保存承認がある場合は指定先へ進み、承認がない場合は保存しない。この違いを応答と操作記録で確認できる。
- 状態: [Spec 3a の設計書](2026-12-04-interview-followup-design.md)を作成し、承認済み。[Spec 3a の plan](../plans/2026-12-04-interview-followup.md)に従って実装し、再評価は25/30回合格。明示済みの保存承認を引き継ぐ課題は3/3だったが、新規5課題の合格回数と実行エラー0件の条件は未達だった。[Spec 3b への引き継ぎ](../../evaluations/interview-alignment.md#spec-3b-への引き継ぎ)に残った問題を記録した。Spec 3d の評価で全11課題がそれぞれ 2/3 以上だったことで、合格の条件を満たしたとみなし、完了。

### Spec 3b — 設計面談と合意の記録に残った課題

- 目的と範囲: Spec 3a の再評価で残った、質問の分かりやすさ、合意・AI の決定・未決事項の区別、保存時の調査とターン上限の問題を扱う。明示済みの保存承認を引き継ぐ動作は維持する。HTML の作成規則と自動化は Spec 4 が扱う。
- 完了の目安: 判断に必要な質問を平易に出し、合意・AI の決定・未決事項を区別できることを操作記録と保存された設計書で確かめる。比較で実行エラーがなく、Spec 3 と Spec 3a の未達条件を満たしたかを記録する。
- 状態: [Spec 3b の設計書](2026-12-08-interview-open-items-case-names-design.md)を作成し、承認済み。この設計書は、[評価の実行を分ける版](2026-12-07-interview-open-items-split-run-design.md)と[最初の設計書](2026-12-07-interview-open-items-design.md)を置き換えたものである。[Spec 3b の plan](../plans/2026-12-08-interview-open-items-case-names.md)に従って実装し、評価を5回実行したが、評価の合格の条件に届かず、2026-12-09 に人の判断で止め、残りは Spec 3c が引き継いだ。Spec 3d の評価で全11課題がそれぞれ 2/3 以上だったことで、合格の条件を満たしたとみなし、完了。

### Spec 3c — 設計面談の評価の締めくくり

- 目的と範囲: Spec 3b の評価で残った問題を締めくくる。未決事項が決まるまでの扱いを未決事項の中だけに書く規則を足し、`reexplain-on-confusion` で `sdd-design` を読み込ませ、合格の条件を各課題 2/3 以上に変えて全11課題を評価する。Spec 3b の結果を未達として記録する。
- 完了の目安: 全11課題がそれぞれ 2/3 以上合格する。直しと再評価は1回まで。合格したら Spec 3、3a、3b、3c をまとめて完了として記録する。
- 状態: 完了。[Spec 3c の設計書](2026-12-11-interview-closeout-design.md)を作成し、承認済み。Spec 3c の時点の評価は未達だった（[Spec 3c の評価](../../evaluations/interview-alignment.md#spec-3c-の評価)）。Spec 3d の評価で全11課題がそれぞれ 2/3 以上だったことで、合格の条件を満たしたとみなす。

### Spec 3d — HTML の保存前の検査

- 目的と範囲: Spec 3c の評価で失敗した HTML の保存手順を直す。Claude Code で、検査に落ちる HTML の保存を保存前に止め、指紋と見出しの `id` を出す共通コマンドを足す。HTML の自動作成は Spec 4 が扱う。
- 完了の目安: 設計書を保存する3課題がそれぞれ 2/3 以上合格し、HTML の保存手順による失敗がない。全11課題が 2/3 以上なら、Spec 3、3a、3b、3c も完了として記録する。
- 状態: [Spec 3d の設計書](2026-12-23-html-save-check-design.md)を作成し、承認済み。[Spec 3d の plan](../plans/2026-12-23-html-save-check.md)に従って実装し、評価の合格の条件を満たして完了。結果は [Spec 3d の評価](../../evaluations/interview-alignment.md#spec-3d-の評価)に記録した。

### Spec 4 — HTML の自動作成と読みやすさ

- 目的と範囲: メインのエージェントが対象の Markdown を編集すると、hooks が検知し、subagent などの別の AI が HTML を自動で作成、更新する。AI は構成、図、表現を考えて読みやすい HTML を作る。内容は全部残す。
- 要件: メインのエージェントは HTML の作成を意識しなくてよい。自動起動できる方式が見つからない場合は人に相談し、メインに起動を指示する方式へ置き換えない。
- 完了の目安: メインは Markdown だけを編集し、HTML が自動で作成、更新されて機械チェックを通る。内容の欠落がなく、人が読みやすさを確認する。
- 影響: 「HTML は自動作成しない」という現在の扱いが変わる。
- 状態: 完了。[Spec 4 の新しい設計書](2026-12-24-html-auto-authoring-wait-design.md)は承認済み。[新しい実装計画](../plans/2026-12-24-html-auto-authoring-wait.md)に従って実装した。[人の確認](../../evaluations/html-auto-authoring.md#人の判定)は3件とも3点すべてを満たし、やり直していない。Spec 4 の時点の評価は未達だった（[Spec 4 の評価と確認の記録](../../evaluations/html-auto-authoring.md#完了の記録)）。Spec 4a の再評価で保存の3課題がそれぞれ 2/3 以上だったことで、合格の条件を満たした。[最初の設計書](2026-12-24-html-auto-authoring-design.md)と[最初の実装計画](../plans/2026-12-24-html-auto-authoring.md)は、これらで置き換える。

### Spec 4a — HTML の確認の聞き直しと、設計書を読む採点

- 目的と範囲: Spec 4 で残った条件を扱う。確認する AI が抜かした項目だけを聞き直し、返答と下書きを記録する。保存の2課題の AI 採点に、保存された設計書を読ませる。評価の道具の費用の計算と、操作記録が断片になる問題も直す。
- 完了の目安: 採点者が正しい設計書と誤った設計書を見分けることを確かめたうえで、保存の3課題がそれぞれ 2/3 以上合格する。合格すれば、Spec 4 も完了とする。
- 状態: 完了。[Spec 4a の設計書](2026-12-24-html-check-and-grading-design.md)は承認済み。[Spec 4a の plan](../plans/2026-12-24-html-check-and-grading.md)に従って実装した。AI 採点の対象を操作記録から保存された設計書に変え、採点文を1回直した後の再評価で、保存の3課題がそれぞれ 2/3 以上合格した。ただし、`save-open-item-after-ask` は最初の評価が 1/3 で、再評価の合格には票が割れた1件がある。結果は [Spec 4a の評価](../../evaluations/html-auto-authoring.md#spec-4a-の評価)に記録した。

### Spec 5 — plan の改善

- 目的と範囲: 機能を端から端まで通す Task の分割、Task の依存関係、重点確認欄を検討する。
- 完了の目安: Spec 1 の課題で変更前後を比較する。
- 状態: 見送り。現時点で plan に困りごとがないため、2026-12-25 に人の判断で見送った。設計書は作成していない。
- 再開の条件: plan が原因の手戻りが実際に起きたとき、または Spec 6 の比較で Task の形式の変更が必要と分かったとき。

### Spec 6 — 実行方式と完了検証

- 目的と範囲: 承認済みの plan を実装する時間と費用を減らすため、Task ごとに担当 AI が実装する今の方式、普段はメインが実装する方式、小さな Task だけメインが実装する方式を Claude Code で比べる。完成後に別の AI が1回確かめる効果も測る。結果を見て人が選び、Claude Code の `sdd-execute` に反映する。Claude Projects と `/goal` は扱わない。
- 完了の目安: 3方式の時間、費用、品質の比較と、人の選択と理由が残る。現状維持も結論にできる。
- 状態: 完了。[Spec 6 の設計書](2026-12-25-execution-mode-comparison-design.md)は承認済み。[Spec 6 の plan](../plans/2026-12-25-execution-mode-comparison.md)に従って比較し、3方式とも 9/9 回合格した。人が、普段はメインが実装する方式と、全 Task の完了後に別の AI が1回確かめる手順を選び、Claude Code の `sdd-execute` に反映した。会話が自動で要約された後に担当 AI へ切り替える動作は、確かめていない。結果、選択、理由は [Spec 6 の評価](../../evaluations/execution-modes.md#人の選択)に記録した。

### Spec 7 — Superpowers 由来 skill の更新

- 目的と範囲: 取り込み済みの 6.3.0 と、設計時点の最新 7.1.0 との差分を調べ、必要なものを取り込む。この pack で変えた規則は維持する。同じ種類の問題が見つかった `task-brief` と `sdd-finish` も直す。
- 完了の目安: 差分ごとの採否と比較結果が残る。
- 状態: 完了。[Spec 7 の設計書](2026-12-25-superpowers-skills-update-design.md)は承認済み。[Spec 7 の plan](../plans/2026-12-25-superpowers-skills-update.md)に従って、7.1.0 までの差分の採否を決めて取り込んだ。変更前後の比較は、レビューが 0/3 から 3/3、片付けが 2/3 から 3/3 で、合格の条件を満たした。TDD の全テストは変更前から 3/3 で効果は不明だが、人が残すと決めた。結果と理由は[Spec 7 の評価](../../evaluations/superpowers-skills-update.md)に記録した。

### Spec 8 — 振り返り

- 目的と範囲: 実行で起きた失敗を、eval の課題、自動チェック、skill に戻す手順を作る。編集は承認後に行う。
- 完了の目安: 実際の失敗1件を eval の課題にできる。
- 状態: 完了。[Spec 8 の設計書](2026-12-25-failure-retrospective-design.md)は承認済み。[Spec 8 の plan](../plans/2026-12-25-failure-retrospective.md)に従って実装し、評価した。見落としの課題は3回とも不合格で、3回とも確かめる AI が変更を指摘しなかった。実装の終わりの提案は、変更前が 0/3、変更後が 2/3 で、合格の条件を満たした。結果は[失敗の振り返りの記録](../../evaluations/failure-retrospectives.md)にある。完成後の確認の指摘は1件で、別の会話で同じ plan を再開すると、断った提案をもう一度聞くことがある。plan の承認の前に人へ伝えた範囲なので、直していない。2026-12-26 の見直しでも、今回は直さないと人が決めた。

### 完了後の修正 — 完成後の確認の見落とし

- 目的と範囲: 完成後に確かめる AI が、変えてはいけないファイルの変更を見落とす問題を直す。Git の履歴を読めない AI に、実装の開始時からの差分をファイルで渡す。確認の回数と、AI に許す道具は変えない。
- 完了の目安: Spec 8 で作った見落としの課題で、3回のうち2回以上、確かめる AI 自身が変更を指摘する。
- 進め方: 小さな変更として扱い、チャットで設計の承認を得た。spec と plan は作っていない。
- 状態: 完了。修正前の 0/3 から 3/3 になった。大きな差分では確かめていない。結果は[確認の指示の修正の結果](../../evaluations/failure-retrospectives.md#確認の指示の修正の結果failure-retro-fix-2)に記録した。

## 依存関係と設計順

提案する順番は、先行修正、Spec 1、2、3、3a、3b、3c、3d、4、4a、6、7、8 の順。Spec 5 は見送り、再開するときに順番を決め直す。見送った Spec 5 を除き、すべて完了した。Spec 8 の後に候補としていた、完成後の確認の指示の修正も完了した。このロードマップで決まっている次の作業はない。

| 対象 | 必須の前提 | 推奨の前提 | 理由 |
|---|---|---|---|
| 先行修正 | なし | なし | 確認済みの欠陥で、独立して直せる |
| Spec 1 | なし | なし | 以降の比較の土台になる |
| Spec 2 | Spec 1 | なし | 規則を変えていないことを比較で確かめる |
| Spec 3 | Spec 1 | Spec 2 | 長すぎる skill に規則を足すと状況が悪くなる |
| Spec 3a | Spec 1、Spec 3 の評価記録 | Spec 2 | 評価で残った失敗を切り分け、既存の規則と比較条件を使う |
| Spec 3b | Spec 1、Spec 3 と Spec 3a の評価記録 | Spec 2 | 基準と再評価の操作記録から、質問、決定の記録、実行エラーの原因を切り分ける |
| Spec 3c | Spec 1、Spec 3b の評価記録 | Spec 2 | Spec 3b の評価の操作記録から、未決事項の書き方、課題の不備、合格の条件を見直す |
| Spec 3d | Spec 1、Spec 3c の評価記録 | Spec 2 | Spec 3c の評価で失敗した HTML の保存手順を直す |
| Spec 4 | Spec 1 | Spec 2、Spec 3d | 変更前後の比較が必要で、skill の整理後に指示を変える。HTML の保存前の検査を使う |
| Spec 4a | Spec 4 の実装と評価記録 | なし | Spec 4 で残った条件を扱う |
| Spec 5（見送り） | Spec 1 | なし | 再開する場合は変更前後を比較する |
| Spec 6 | Spec 1、先行修正 | なし | 台帳を直してから、現在の Task の形式を前提に実行方式を比べる |
| Spec 7 | Spec 1 | なし | 取り込みの影響を比較する |
| Spec 8 | Spec 1 | Spec 2 から Spec 7（見送った Spec 5 を除く） | 失敗を戻す先の形式が決まってから作る |

## 共通する契約の所有

| 契約 | 所有 | 利用する側 |
|---|---|---|
| eval の課題、採点、基準の記録、費用の上限 | Spec 1 | Spec 2 から Spec 8 |
| skill の構成と長さ | Spec 2 | Spec 3 から Spec 8 |
| 面談の進め方、合意と仮定の区別、設計書の書き方 | Spec 3 | Spec 3a、Spec 3b、Spec 3c、Spec 5、Spec 6 |
| HTML の作成規則と自動作成 | Spec 4 | 対象文書を保存する全工程 |
| HTML の確認の聞き直しと記録、保存された文書を読む採点、評価の費用の計算 | Spec 4a | 対象文書を保存する全工程、以降の比較 |
| HTML の保存前の検査と、指紋と `id` を出すコマンド | Spec 3d | Spec 4、対象文書を保存する全工程 |
| plan の Task の形式 | 現在の `sdd-plan`（Spec 5 を再開した場合は Spec 5） | Spec 6 |
| 完了判定、実行台帳、レビューの扱い | Spec 6（plan ごとの分離は先行修正） | Spec 8、`sdd-finish`、`sdd-review-fix` |

## 未決事項

残っている未決事項はない。開始時と途中で未決だった項目は、次のとおり決まった。

| 内容 | 影響する作業 | 決まったこと |
|---|---|---|
| eval の費用の上限と使うモデル | Spec 1 以降の比較 | [Spec 1 の設計書](2026-12-02-eval-foundation-design.md)で決めた。上限は実行のたびに人が示し、モデルは `claude-sonnet-5-5` を使う |
| `claude plugin eval` で面談や自動チェックまで試せるか。できなければ別の方式を相談する | Spec 1 | [Spec 1 の設計書](2026-12-02-eval-foundation-design.md)で、`claude plugin eval` を土台にすると決めた。面談は1回分のやり取りで確かめる |
| 認識のずれの実例 | Spec 3 の課題 | 人に確かめ、実例はなかった。[Spec 3 の設計書](2026-12-03-interview-alignment-design.md)で、想定の失敗から課題を作ると決めた |
| 最初の質問までに何を確認するか、どの保存承認を引き継ぐか、何を評価の証拠として残すか | Spec 3a | [Spec 3a の設計書](2026-12-04-interview-followup-design.md)で決めた |
| 質問に使う言葉、合意と AI の決定の照合、未決事項がある場合の保存手順をどう見直し、どの条件で比較するか | Spec 3b | [Spec 3b の設計書](2026-12-08-interview-open-items-case-names-design.md)で決めた。合格の条件は、後に [Spec 3c の設計書](2026-12-11-interview-closeout-design.md)で見直した |

## 対象外

- 内容を要約や省略に置き換える HTML。冒頭の要点の追加は対象外にしない。
- Markdown を正式版とする扱いの変更。
- Claude Projects と `/goal` を使う実行方式の比較。
- CI などで eval を自動実行すること。
- OpenCode での変更前後の効果の比較と、Cursor の効果測定。
- Task の並列実装。
- 過去の spec と plan の書き換え。
