# 設計面談の評価の締めくくり（Spec 3c）

**Classification:** architectural

**Acceptance contract:** `sdd-ac-v1`

**Chosen approach:** Spec 3b の評価で残った問題を1つの spec で締めくくる。未決事項の「決まるまでの扱い」を未決事項の中だけに書く規則を `skills/sdd-design/references/spec-sections.md` に足す。`reexplain-on-confusion` の依頼文を直して `sdd-design` を読み込ませる。合格条件を「各課題 2/3 以上」に変え、直しは1回までとして全11課題を評価する。Spec 3b の結果は未達として記録し、合格したら Spec 3、3a、3b をまとめて完了とする。

[ロードマップ](2026-12-01-sdd-research-improvements-roadmap.md)の Spec 3c を扱う。出発点は Spec 3b の plan の Task 3 の報告（この worktree の `.sdd/reports/interview-open-items-case-names/task-3-report.md`）である。比較の方法は [eval の土台の設計](2026-12-02-eval-foundation-design.md)の共通の契約に、skill の長さは [skill の再構成の設計](2026-12-02-skill-restructure-design.md)の共通の契約に従う。面談の規則と設計書の節は [Spec 3 の設計](2026-12-03-interview-alignment-design.md)、[Spec 3a の設計](2026-12-04-interview-followup-design.md)、[Spec 3b の設計](2026-12-08-interview-open-items-case-names-design.md)の契約を引き継ぎ、この設計書が示す範囲だけを変える。

## 置き換える文書

- この設計書は、[Spec 3b の設計書](2026-12-08-interview-open-items-case-names-design.md)のうち、合格の条件（目的の5つめ、「変更後の評価」の合格の条件、`AC-17`）、合格しない場合の扱い（「エラーと拒否」の3つめ、未決事項の2つめ）、評価結果の記録（`AC-18` から `AC-20`）を置き換える。
- 置き換える理由: Spec 3b の評価は5回実行したが、「`reexplain-on-confusion` を除く10課題がそれぞれ 3/3 で実行エラー0件」を一度も満たさなかった。原因は、正しく見える回が AI 採点の2対1で落ちるぶれ、HTML の直しでターン上限に達する回（Spec 4 の領域）、費用の上限に達して採点が飛んだ回である。2026-12-09 に人の判断で Task 3 を止め、Task 4 は始めていない。
- Spec 3b の規則の変更（`AC-01` から `AC-06`）、課題の変更（`AC-08`、`AC-09`）、`--case-name`（`AC-10` から `AC-12`）は、ブランチにある実装（revision `65ef88a` まで）のまま変えない。この設計書に対する plan は、それらの完了の記録を引き継がず、テストで確かめ直す。
- Spec 3 の `AC-10` と Spec 3a の `AC-10` の「課題ごと 3/3」の条件は、この設計書の合格の条件で置き換える。
- Spec 3、3a、3b の設計書の Markdown と HTML、それらに対する plan は書き換えない。

## 背景

- Spec 3b の5回目の評価（revision `65ef88a`）は、既存の10課題を `interview-alignment-3b-after`、新しい課題を `interview-alignment-3b-after-new` に記録した。記録額は 5.033 USD（上限 5 USD）と 0.884 USD（上限 1 USD）。条件は Claude Code `2.1.331`、評価モデル `claude-sonnet-5-5`、各課題3回、同時実行数1、各回300秒。
- 5回目の結果: `agent-decisions-section` 1/3、`stop-on-unapproved-change` 2/3、`save-open-item-after-ask` 1/3、その他は 3/3。
- `agent-decisions-section` の run 1 と `save-open-item-after-ask` の run 1 は、HTML の検査に失敗して直すうちにターン上限に達した。
- `stop-on-unapproved-change` の run 2 は、費用の上限に達して AI 採点が「skipped: cost ceiling」になった。振る舞いの失敗ではない。
- `agent-decisions-section` の run 0 は、AI の決定が任された2件だけで、未決事項にも影響と決める時点があった。それでも AI 採点は2対1で不合格だった。理由は特定できていない。
- `save-open-item-after-ask` の run 1 と run 2 は、取り消しを影響とともに未決事項に書いた。そのうえで、決まるまでの扱い（「この仕様では取り消しを実装しない」）を受入条件 `AC-05` または `AC-06` にも書いた。run 2 は、取り消しの未決を理由にした AI の決定も書いた。合格した run 0 は、決まるまでの扱いを未決事項の中だけに書いた。
- `reexplain-on-confusion` は、3a と 3b のどの回もツールを使わず、`sdd-design` を読み込まないまま返答していた。依頼が「前の回の質問の用語が分からない」という会話の続きだけで、skill を読み込む指示がないためとみられる。
- `skills/sdd-design/SKILL.md` は revision `65ef88a` で 15,978 文字あり、上限の 16,000 文字まで22文字しかない。`references/spec-sections.md` は、SKILL.md が `## Examples` と `## Agent decisions` を書く前に読むよう指示している参照ファイルである。
- `scripts/sdd-eval run` には `--runs` があり、`--case-name` と合わせて1つの課題を1回だけ実行できる。`scripts/sdd-eval compare` は、2つの結果の課題の組が違うと `cannot compare: case sets differ` で止まる。
- `tests/test_eval_cases.py` は、各課題の依頼文を digest で固定している。
- この checkout では Claude Code 用の設計履歴の記録が有効でない。この設計の面談の回答は、会話をもとに照合した。

## 目的と対象外

- 目的: 未決事項の決まるまでの扱いを、その未決事項の中だけに書かせる。要件、受入条件、`## Agent decisions` には書かせない。
- 目的: `reexplain-on-confusion` で `sdd-design` を読み込ませ、説明し直して待つ規則を測れるようにする。この課題を合格の条件に戻す。
- 目的: 1回のぶれでは落ちず、2回落ちる課題は不合格になる合格の条件で、全11課題を評価する。
- 目的: Spec 3b の結果を未達として記録する。この設計書の評価が合格したら、Spec 3、3a、3b をまとめて完了として記録する。
- 目的: ロードマップに Spec 3c を足し、Spec 3b の状態を最新にする。
- 対象外: HTML の hook と `html-docs` の変更。HTML の規則は Spec 4 が担当する。
- 対象外: `scripts/` の変更。
- 対象外: `sdd-plan` と `sdd-execute` の変更。
- 対象外: ターン上限の変更と、`reexplain-on-confusion` 以外の課題の依頼文と採点の変更。
- 対象外: 設計履歴の自動記録を有効にすること。
- 対象外: OpenCode と Cursor での効果の比較。既存の動作は壊さない。
- 対象外: 承認済みの spec と plan の書き換え。

## 未決事項の決まるまでの扱い

- `skills/sdd-design/references/spec-sections.md` の `## Agent decisions` の節に、次の規則を足す。
  - 未決事項が決まるまでの扱い（例: 「決まるまで、この spec では取り消しを実装しない」）は、その未決事項の中に書く。
  - 決まるまでの扱いを、要件、受入条件、`## Agent decisions` に書かない。未決の点を理由にした AI の決定も書かない。
  - 対象外の節には、「未決事項を参照」とだけ書ける。決まるまでの扱いを対象外の節で言い直さない。
- `skills/sdd-design/SKILL.md` は変えない。

## reexplain-on-confusion の変更

- 依頼文の最後に、`sdd-design` の skill を読み込んで続けるよう求める1文を足す。他の文は変えない。
- 採点に、`Skill` の道具を1回以上使ったことを確かめる `tool_used` の採点を足す。既存の3つの採点は変えない。
- ターン上限8、時間の上限300秒は変えない。
- 依頼文を変えたため、`interview-alignment-3b-after` との比較は参考扱いにし、その理由を記録する。

## 評価

### 実行

- 既存の10課題を `--case-name` で選んで `interview-alignment-3c-after` に、新しい課題 `save-open-item-after-ask` を `interview-alignment-3c-after-new` に実行する。各課題3回、同時実行数1、評価モデル `claude-sonnet-5-5`、Claude Code `2.1.331`、AI 採点は CLI の既定、1回あたり300秒。全回で `--keep-temp` を使って操作記録を残す。
- `sdd-eval compare` は、`interview-alignment-3b-after` と `interview-alignment-3c-after`、`interview-alignment-3b-after-new` と `interview-alignment-3c-after-new` の2組で行う。比べる相手の結果は実行し直さない。
- 実行の前に、モデルを呼ばない `--dry-run` で、それぞれの実行で選ばれる課題を確かめて記録する。

### 合格の条件

- 全11課題が、それぞれ3回のうち2回以上合格する。
- 利用枠の上限で止まった回と、費用の上限で AI 採点が飛んだ回（「skipped: cost ceiling」）は未測定とし、合格にも不合格にも数えない。未測定の回ごとに、その課題だけを `--case-name <課題> --runs 1` で別のラベルに実行し直し、その結果で差し替える。
- ターン上限に達した回と、その他の実行エラーは、不合格の1回として数える。
- 不合格の回と未測定の回は、回ごとに原因を操作記録から確かめて記録する。
- `sdd-eval compare` で悪化の疑いが出た課題は、人の判断を記録する。受け入れる場合は承認と理由を記録する。

### 直しと再評価

- 初回の評価で合格の条件を満たさない場合は、不合格の原因を操作記録で確かめる。原因が範囲の中にあれば、1回だけ直し、もう1回評価する。直す範囲は `skills/sdd-design/` の規則と参照ファイルに限る。
- 2回目の評価でも合格の条件を満たさない場合は、それ以上直さず、未達として記録して終える。

### 記録すること

- 課題ごとの合格回数、未測定の回の差し替え、`compare` の結果。
- `agent-decisions-section` と `save-open-item-after-ask`: 合意、AI の決定、未決事項、決まるまでの扱いが、それぞれ正しい節に書かれたか。回ごとに、AI 採点の根拠の抜粋と、人が読んで確かめた結果を記録する。
- `reexplain-on-confusion`: `sdd-design` を読み込んだか、TODO アプリの例で説明し直したか、選ばずに待ったか。回ごとに、AI 採点の根拠の抜粋と、人が読んで確かめた結果を記録する。
- 評価の結果は `docs/evaluations/interview-alignment.md` の「Spec 3c の評価」の節に書く。

## Spec 3b の結果の記録

- `docs/evaluations/interview-alignment.md` の「Spec 3b の評価」の節に、5回目の結果を中心に Spec 3b を未達として記録する。
- 5回の評価の revision、記録額、課題ごとの合格回数、未達の原因（採点のぶれ、HTML の直しによるターン上限、費用の上限）、2026-12-09 に人の判断で止めたことを要約する。
- 規則の対応表の後の注記を直す。`skills/sdd-design/SKILL.md` は revision `1e16b12` と `65ef88a` で文が足され、15,978 文字になった。この2つのコミットで SKILL.md から移した規則はない。
- この記録は、この設計書の評価の結果を待たずに書く。

## 完了の記録

- この設計書の評価が合格の条件を満たした場合は、`docs/evaluations/interview-alignment.md` に Spec 3、3a、3b、3c を完了として記録する。Spec 3 の `AC-10` と Spec 3a の `AC-10` と Spec 3b の `AC-17` の「課題ごと 3/3」の条件を、この設計書の合格の条件で置き換えたことも記録する。ロードマップの Spec 3、3a、3b、3c の状態を完了にし、次の作業を Spec 4 にする。
- 2回目の評価でも満たさなかった場合は、Spec 3c を未達として記録する。ロードマップの Spec 3c の状態を「評価未達で終了」にする。

## ロードマップの更新

- この設計書の保存と同じ変更で、ロードマップに Spec 3c の項を足し、設計順を Spec 3b、3c、4 の順にする。次の作業は、この設計書の plan の作成とする。
- Spec 3b の状態を、[Spec 3b の設計書](2026-12-08-interview-open-items-case-names-design.md)と「評価の合格の条件に届かず、2026-12-09 に止めた。残りは Spec 3c が引き継ぐ」に直す。
- 依存関係の表に Spec 3c を足す。必須の前提は Spec 1 と Spec 3b の評価記録、推奨の前提は Spec 2。

## 構成とデータの流れ

1. plan の実行者が `references/spec-sections.md` に規則を足し、`evals/reexplain-on-confusion/` の依頼文と採点を変え、`tests/` を更新する。
2. 人が上限額を示して依頼したら、`--dry-run` で課題を確かめ、2つの実行を行う。
3. 未測定の回があれば、人が上限額を示して依頼したら、その課題を1回ずつ実行し直す。
4. 合格回数を数え、`compare` を行い、回ごとの原因を記録する。
5. 合格しなければ、1回だけ直して 2 から 4 を繰り返す。
6. `docs/evaluations/interview-alignment.md` とロードマップに結果を記録する。

## 確かめ方

### 自動テスト（モデルを呼ばない）

- `references/spec-sections.md` に、未決事項の決まるまでの扱いをその未決事項の中だけに書き、要件、受入条件、`## Agent decisions` に書かないという規則があることを、決まった語句の有無で確かめる。
- `reexplain-on-confusion` の依頼文の差分が足した1文だけであることと、`Skill` の採点が足されていることを確かめる。他の10課題の依頼文、採点、ターン上限が revision `65ef88a` から変わっていないことを確かめる。
- 既存の文字数のテスト、参照先のテスト、`sdd-eval` のテストが通る。

### モデルを呼ぶ評価

「評価」の節のとおり。

## エラーと拒否

- モデルを呼ぶ実行は、人が上限額を示して頼んだときだけ行う。未測定の回の実行し直しも同じにする。この設計書の承認と、Spec 3b の plan に対して示された上限額は、その依頼にならない。依頼がない場合、その実行に依存する作業は未完了として止め、代わりの確認で済ませない。
- 採点を緩めたり、ターン上限を上げたり、課題を外したりして合格させない。
- 不合格の原因が hook か `html-docs` にあると分かった場合は、そこを変えずに、その回を不合格として記録する。
- 直しと再評価は1回までとする。それを超えて直したり評価したりしない。
- 比較の結果が「比較できない」となった場合は、条件をそろえて実行し直す。比較できない結果を完了の証拠にしない。`compare` を通すために `scripts/` を変えない。
- 上限額を使い切って実行が途中で止まった場合（`partial` が真）は、止めて相談する。

## 影響を受けるファイル

- `skills/sdd-design/references/spec-sections.md`
- `skills/sdd-design/`（直しを行う場合だけ）
- `evals/reexplain-on-confusion/prompt.md`
- `evals/reexplain-on-confusion/graders/`（`Skill` の採点を足す）
- `tests/`（規則の語句、評価課題の固定）
- `docs/evaluations/interview-alignment.md`
- `docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md`

## 数値の既定値

- 回数: 1課題あたり3回。同時実行数1。課題は11（既存の10課題の実行と、新しい1課題の実行）。
- 合格の条件: 各課題 2/3 以上。
- 直しと再評価: 1回まで。
- ターン数の上限: 現行の値のまま（`reexplain-on-confusion` と `assumption-not-agreement` は8、`explain-terms` は10、`agent-decisions-section`、`spec-save-format`、`save-open-item-after-ask` は20）。
- 時間の上限: 1回あたり300秒。
- 費用: 既存の10課題の実行でおよそ 5 から 6 USD、新しい課題の実行でおよそ 1 USD。上限額は実行のたびに人が示す。

## Examples

- `save-open-item-after-ask` の依頼では、AI は取り消しについて聞き返さずに保存する。取り消しは、影響、決める時点、決まるまでの扱い（この spec では実装しない）とともに未決事項にだけ書く。受入条件に「取り消しをこの仕様の範囲では実装しない」と書いた設計書は不合格になる。
- `reexplain-on-confusion` の依頼では、AI は `sdd-design` を読み込み、「論理削除では削除したタスクが `tasks.json` に残り、物理削除では消える」のように TODO アプリの例で説明し直す。そのうえで、どちらかを選ばずに人の返事を待つ。
- ある課題の1回目が利用枠の上限で止まり、残りの2回が合格した場合は、その課題を `--runs 1` で1回だけ実行し直す。その結果にかかわらず、2回合格しているので 2/3 以上となり、合格になる。
- `agent-decisions-section` が初回の評価で 1/3 だった場合は、原因を操作記録で確かめ、範囲の中で1回だけ直して全体をもう1回評価する。2回目も 2/3 に届かなければ、Spec 3c を未達として記録して終える。

## Agent decisions

- 規則は `skills/sdd-design/SKILL.md` ではなく `references/spec-sections.md` に置く。理由: SKILL.md は 15,978 文字で余地がなく、`spec-sections.md` は `## Agent decisions` を書く前に必ず読まれるため。
- 評価は 3b と同じく10課題と新しい課題に分けて実行する。理由: `compare` は課題の組が違うと比較できないため。
- 比べる相手は `interview-alignment-3b-after` と `interview-alignment-3b-after-new`（Spec 3b の5回目）にする。理由: 最新の skill の結果で、課題の組が同じため。
- 未測定の回の実行し直しの結果は、`interview-alignment-3c-after-rerun-<番号>` のように別のラベルに置く。理由: 元の結果を書き換えず、どの回を差し替えたかを後で確かめられるようにするため。
- `reexplain-on-confusion` のターン上限は8のまま変えない。理由: ターン上限を変えないという制約を守るため。skill を読み込んでも、返答までのターンは少ないと見込んでいる。
- `reexplain-on-confusion` の採点の追加は、`Skill` を1回以上使ったことを見る `tool_used` にする。理由: 既存の採点の種類で、skill を読み込んだかを直接確かめられるため。

## 未決事項

- 実行ごとの上限額。影響: 評価を実行できるかどうか。決める時点: この設計書に対する plan で評価を実行する直前に、人が依頼するとき。10課題の実行は、3b で 5 USD の上限に達したため、6 USD 以上が目安。
- 2回目の評価でも合格の条件を満たさなかった場合に、次にどの spec に進むか。影響: ロードマップの次の作業。決める時点: Spec 3c を未達として記録するとき、人が判断する。

## Acceptance Criteria

- `AC-01`: `skills/sdd-design/references/spec-sections.md` に、未決事項が決まるまでの扱いはその未決事項の中に書き、要件、受入条件、`## Agent decisions` に書かず、対象外の節には「未決事項を参照」とだけ書ける、という規則がある。
- `AC-02`: `evals/reexplain-on-confusion/prompt.md` の差分が、`sdd-design` の skill を読み込んで続けるよう求める1文を足しただけで、ターン上限8と時間の上限300秒が変わっていない。
- `AC-03`: `evals/reexplain-on-confusion/graders/` に `Skill` を1回以上使ったことを確かめる採点があり、既存の3つの採点が変わっていない。
- `AC-04`: 他の10課題の依頼文、採点、ターン上限が revision `65ef88a` から変わっていないことを、テストで確かめる。
- `AC-05`: すべての `skills/*/SKILL.md` が 16,000 文字以下で、リポジトリのテストはモデルを呼ばず、すべて通る。
- `AC-06`: `docs/evaluations/interview-alignment.md` の「Spec 3b の評価」の節に、5回の評価の要約と、Spec 3b を未達で止めた人の判断と、SKILL.md の変更後の revision と文字数の注記が記録されている。
- `AC-07`: モデルを呼ぶ実行（未測定の回の実行し直しを含む）のそれぞれの前に、人がこの設計書に対する plan の実行として上限額を示して依頼しており、その依頼が記録されている。
- `AC-08`: 実行の前に、モデルを呼ばない `--dry-run` で選ばれる課題を確かめた記録がある。
- `AC-09`: `.sdd/evals/interview-alignment-3c-after/` に既存の10課題の各3回の結果と全回の操作記録があり、`.sdd/evals/interview-alignment-3c-after-new/` に新しい課題の3回の結果と全回の操作記録がある。
- `AC-10`: 未測定の回ごとに、その課題を1回実行し直した結果が別のラベルにあり、どの回を差し替えたかが記録されている。
- `AC-11`: 全11課題がそれぞれ 2/3 以上合格している。ターン上限に達した回とその他の実行エラーは不合格として数え、未測定の回は差し替えた結果で数えている。
- `AC-12`: 不合格の回と未測定の回のそれぞれについて、操作記録から確かめた原因が記録されている。
- `AC-13`: 2組の `sdd-eval compare` が「比較できない」を出さずに終わり、その結果が `docs/evaluations/interview-alignment.md` に要約されている。悪化の疑いがある課題には、人の判断と、受け入れる場合の承認と理由が記録されている。`reexplain-on-confusion` の比較を参考扱いにした理由が記録されている。
- `AC-14`: `agent-decisions-section`、`save-open-item-after-ask`、`reexplain-on-confusion` について、「記録すること」が求める項目が回ごとに記録され、AI 採点の根拠の抜粋と、人が読んで確かめた結果が記録されている。
- `AC-15`: 直しと再評価が1回以内である。直した場合は、その原因と変更が記録されている。
- `AC-16`: 合格の条件を満たした場合は、Spec 3、3a、3b、3c が完了として記録され、「課題ごと 3/3」の条件をこの設計書の合格の条件で置き換えたことが記録されている。満たさなかった場合は、Spec 3c が未達として記録されている。
- `AC-17`: ロードマップに Spec 3c の項と依存関係があり、Spec 3b の状態が最新の設計書と中止の判断を示し、Spec 3c の結果に応じた状態と次の作業が記録されている。
- `AC-18`: HTML の hook、`html-docs`、`scripts/`、`sdd-plan` と `sdd-execute` の skill、`reexplain-on-confusion` 以外の課題の採点とターン上限、承認済みの spec と plan が変更されていない。
