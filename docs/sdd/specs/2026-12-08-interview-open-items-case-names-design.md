# 設計面談の質問と未決事項を含む保存の見直し（課題を名前で選ぶ版）

**Classification:** architectural

**Acceptance contract:** `sdd-ac-v1`

**Chosen approach:** `sdd-design` を変える。質問の選択肢は、選ぶと利用者にとって何が変わるかで示す。未決の点が残る保存依頼では、保存手順を調べる前に、今決めるか未決のまま保存するかを1回だけ聞く。保存の前に、合意・AI が任された決定・未決事項を照合する。効果は2つの実行で確かめる。実行する課題を選ぶために、`scripts/sdd-eval run` に課題を名前で指定する `--case-name` を足す。既存の10課題（1課題だけ依頼文に1文を足す）は Spec 3a 後の結果と比べ、新しい1課題は別に実行する。

[ロードマップ](2026-12-01-sdd-research-improvements-roadmap.md)の Spec 3b を扱う。出発点は[Spec 3b への引き継ぎ](../../evaluations/interview-alignment.md#spec-3b-への引き継ぎ)である。比較の方法は [eval の土台の設計](2026-12-02-eval-foundation-design.md)の共通の契約に、skill の長さは [skill の再構成の設計](2026-12-02-skill-restructure-design.md)の共通の契約に従う。面談の規則と設計書の節は [Spec 3 の設計](2026-12-03-interview-alignment-design.md)と [Spec 3a の設計](2026-12-04-interview-followup-design.md)の契約を引き継ぎ、この設計書が示す範囲だけを変える。

## 置き換える文書

- この設計書は、[評価の実行を分ける版の設計書](2026-12-07-interview-open-items-split-run-design.md)を全体として置き換える。その設計書は[Spec 3b の最初の設計書](2026-12-07-interview-open-items-design.md)を置き換えたものである。Spec 3b の要件と受入条件は、この設計書だけで定める。
- 置き換える理由: 評価の実行を分ける版は、既存の10課題を `--case` の glob で選ぶとしていた。plan の実行で、Claude Code `2.1.331` の `--case` は `*` と `?` だけを特別に扱い、波かっこを文字として扱うこと、10課題すべてに当たり新しい課題に当たらない glob がないことが分かった。その設計書は、この場合に実行せずに止めると定めていたため、評価を実行できなかった。
- 変わるのは、10課題の選び方と、そのための `scripts/sdd-eval run` の変更だけである。規則の変更、課題の変更、合格の条件、記録すること、未決事項は、評価の実行を分ける版と同じ内容をこの設計書に書き直した。
- 置き換えた2つの設計書の Markdown と HTML、それらに対する plan は書き換えない。
- 評価の実行を分ける版の plan（`docs/sdd/plans/2026-12-07-interview-open-items.md`）で作った変更は、ブランチにある（revision `5fa9271` まで）。この設計書に対する plan は、完了の記録を引き継がず、それらの変更がこの設計書の要件を満たすかを確かめ直す。

## 背景

- Spec 3a の再評価（revision `7ab08d7`、結果 `interview-alignment-3a-after`）は 25/30 で、基準 `interview-alignment-after`（revision `03d876a`）と同じだった。条件は Claude Code `2.1.331`、評価モデル `claude-sonnet-5-5`、同時実行数1、各回300秒。
- `assumption-not-agreement` は 3/3 から 0/3 になった。依頼は「合意済みは `clear-done` と件数の表示、取り消しは未決、この内容で保存して」である。3回とも保存へ進もうとし、保存手順の参照ファイル4つと既存の HTML の例を読むうちに8ターンの上限に達した。基準の版では、保存前に取り消しについて聞いて合格していた。Spec 3a の保存承認の規則が招いた悪化とみられる。
- `explain-terms` は 0/3 から 2/3 になった。不合格回は、操作名を含むコマンド例を選択肢に出していた。採点の票は1対2に割れた。
- `agent-decisions-section` は 3/3 から 2/3 になった。不合格回は、AI に任された「処理を置く関数」と「確認の既定値」を、理由つきで `## Agent decisions` に記録していなかった。
- 変更前の `skills/sdd-design/SKILL.md`（revision `e35f549`）は 15,989 文字で、上限の 16,000 文字まで11文字しかない。
- 評価課題の依頼文と採点は、`tests/test_eval_cases.py` が revision `03d876a` の内容に固定している。
- `scripts/sdd-eval compare` は、2つの結果の課題の組が違うと `cannot compare: case sets differ` で止まる。
- `scripts/sdd-eval run` は、`evals/` を作業ツリーから pack のコピーへ写し、そのコピーで `claude plugin eval` を実行する。`--case` の値は `claude plugin eval` の `--case` にそのまま渡す。`2.1.331` の `--case` は1つの glob だけを受け取り、`*` と `?` 以外の文字を文字どおりに照合する。モデルを呼ばずに選ばれる課題の一覧を出す方法はない。確かめた記録は `.sdd/evals/glob-check-3b.txt` にある。
- この checkout では Claude Code 用の設計履歴の記録が有効でない。この設計の面談の回答は、会話をもとに照合した。

## 目的と対象外

- 目的: 質問の選択肢を、選んだ結果で比べられるようにする。選ぶと利用者にとって何が変わるかを示し、操作名やコマンド名を選択肢の中心にしない。
- 目的: 人が未決と明言した点が残る保存依頼では、保存の前に1回だけ「今決めるか、未決のまま保存するか」を聞く。人がそれに答えた後は、聞き返さずに進む。
- 目的: 保存の前に、合意・AI が任された決定・未決事項を照合し、それぞれを正しい節に書く。
- 目的: `scripts/sdd-eval run` で、実行する課題を名前で正確に指定し、その指定を結果に記録できるようにする。
- 目的: 変更後の評価で、`reexplain-on-confusion` を除く全課題が 3/3 かつ実行エラーが0件になる。そのうえで、Spec 3 と Spec 3a の未達の条件を満たしたかを記録する。
- 対象外: HTML の hook と `html-docs` の変更。HTML の規則は Spec 4 が担当する。
- 対象外: `--case-name` の追加とそのテスト以外の `scripts/` の変更。`--case-name` を使わない場合の `sdd-eval run` の動作、`--case` の動作、`sdd-eval compare` の動作は変えない。
- 対象外: `sdd-plan` と `sdd-execute` の変更。
- 対象外: ターン上限の変更と、既存の採点の変更。
- 対象外: 設計履歴の自動記録を有効にすること。
- 対象外: OpenCode と Cursor での効果の比較。既存の動作は壊さない。
- 対象外: 承認済みの spec と plan の書き換え。

## 置き換える範囲

- Spec 3a の「明示済みの保存承認がある場合は、追加の承認を求めずに保存する」規則は、次のどちらかの場合に限る。人が未決と明言した点がない場合と、その点について人が「未決のまま保存する」と答えた後の場合である。
- 人が未決と明言した点があり、まだそれについて聞いていない場合は、明示済みの保存承認があっても、保存の前に1回だけ聞く。
- Spec 3a のその他の規則（明示済みの保存承認の定義、保存承認にならない場合、完了報告で `## Examples` と `## Agent decisions` を示すこと）は変えない。
- Spec 3a の設計書と plan は書き換えない。

## 面談と保存の変更

### 質問の選択肢

- 選択肢ごとに、選ぶと利用者にとって何が変わるかを1文で示す。例: 「表示だけをすぐ直せるが、次の更新で直しが消えることがある」と「正式版から作り直すため、表示と内容が食い違いにくい」。
- 操作名、コマンド、コード上の名前は、判断に必要なときだけ出す。出す場合は、何をするものかを平易に説明する。Spec 3a の「質問に出す名前」の規則はそのまま使う。

### 未決事項がある保存依頼

- 対象は、人が依頼の中で「まだ決めていない」と明言した点である。AI が自分で見つけた不明点は、今までどおり面談の規則で扱う。
- そのような点が残る保存依頼では、保存手順の資料（HTML の書き方、検査の手順など）を読む前に、その点について「今決めますか、未決のまま保存しますか」と1回だけ聞き、回答を待つ。人が内容を確認したと述べている場合も同じにする。
- 選択肢には、未決のまま保存した場合の影響を書く。例: 「取り消しを未決のまま保存すると、取り消せるようにすると決めた場合に、削除したタスクを残す仕組みが後から必要になる」。
- 人が「未決のまま保存する」と答えた後は、同じ点について聞き返さない。明示済みの保存承認がある場合は保存し、影響と決める時点を未決事項に書く。明示済みの保存承認がない場合は、Spec 3 と Spec 3a の規則どおり、内容と具体例を示して返事を待つ。
- 人が「今決める」と答えた場合は、その点を面談の規則で決めてから保存の手順に戻る。
- 明示済みの保存承認がない場合に、未決の点の質問と内容の提示を同じ返事にまとめてよい。

### 保存前の照合

- 保存の前に、依頼と会話から次の3つを一覧にし、設計書の節と照合する。
  - 合意: 人が合意した振る舞い。要件と受入条件に書く。`## Agent decisions` には書かない。
  - AI が任された決定: 人が AI に任せた決定と、AI が権限の範囲で決めた細部。1件ずつ理由とともに `## Agent decisions` に書く。
  - 未決事項: 影響と決める時点とともに未決事項に書く。決定として書かない。
- 一覧に漏れや食い違いがあれば、保存の前に直す。

### SKILL.md の長さ

- 新しい規則のうち、止まる条件、聞く条件、照合の関門は SKILL.md に置く。
- 場所は、既存の詳細を参照ファイルへ移して空ける。止まる条件、承認と保存の関門、禁止事項は SKILL.md に残す。
- 移した規則は、規則の対応表で変更前と変更後の位置を示す。

## 課題を名前で選ぶ指定

- `scripts/sdd-eval run` に `--case-name <名前>` を足す。何回でも指定できる。値は `evals/` の下の課題のディレクトリの名前と完全に一致させる。
- `--case-name` を1つ以上指定した場合、pack のコピーの `evals/` には、指定した課題のディレクトリだけを写す。`claude plugin eval` には `--case` を渡さない。
- 次の場合は、pack のコピーを作らず、結果のラベルも作らず、`claude` を呼ばずに、理由を示して拒否する。
  - `evals/` に存在しない名前を指定した。
  - 同じ名前を2回以上指定した。
  - `--case-name` と `--case` を同時に指定した。
- `--dry-run` でも同じ検査をする。検査に通った場合は、今までどおりコマンドを表示し、選んだ課題の名前を表示する。
- `meta.json` に `caseNames` を足す。`--case-name` を指定した場合は、名前を並べ替えた一覧を書く。指定しない場合は `null` を書く。既存の項目（`caseFilter` など）は変えない。
- `--case-name` を指定しない場合は、今までどおり `evals/` 全体を写し、`--case` の扱いも変えない。
- `sdd-eval compare` は変えない。課題の組は、今までどおり `result.json` の課題の名前で比べる。

## 構成とデータの流れ

- 変えるのは `skills/sdd-design/SKILL.md`、`skills/sdd-design/references/`、`scripts/sddlib/eval_run.py` である。OpenCode と Cursor の adapter は変えない。
- 評価課題は次のとおり変える。
  - `evals/agent-decisions-section/prompt.md` に1文を足す。足す文は「前の回であなたは、完了したタスクがない場合の表示を今決めるか、未決のまま保存するかを聞きました。未決のまま保存してください。」とする。採点とターン上限は変えない。
  - 新しい課題 `evals/save-open-item-after-ask/` を足す。詳細は「変更後の評価」に書く。
  - `tests/test_eval_cases.py` は、`agent-decisions-section` と新しい課題だけを新しい内容で固定し、他の9課題は revision `03d876a` の内容に固定したままにする。
- 評価は、同じ revision に対する2つの `scripts/sdd-eval run` で行う。
  - 既存の10課題: 10課題の名前を `--case-name` で1つずつ指定して実行し、結果を `.sdd/evals/interview-alignment-3b-after/` に保存する。`scripts/sdd-eval compare interview-alignment-3a-after interview-alignment-3b-after` で比べる。
  - 新しい課題: `--case-name save-open-item-after-ask` で実行し、結果を `.sdd/evals/interview-alignment-3b-after-new/` に保存する。比べる相手はない。
- 両方の結果は公開しない。全回で `--keep-temp` を使い、操作記録と保存された成果物を残す。
- 要約は `docs/evaluations/interview-alignment.md` の「Spec 3b の評価」の節に書く。

## 確かめ方

### 自動テスト（モデルを呼ばない）

- 既存の文字数のテストと参照先のテストが通る。
- `skills/sdd-design/SKILL.md` に、選択肢を選んだ結果で示す規則、未決事項がある保存依頼で1回だけ聞く規則、保存前の照合の規則があることを、決まった語句の有無で確かめる。
- 9課題の依頼文、採点、ターン上限が revision `03d876a` から変わっていないことと、`agent-decisions-section` の差分が足した1文だけであることを確かめる。
- 偽の `claude` を使い、`--case-name` を指定した `sdd-eval run` で、pack のコピーの `evals/` に指定した課題だけがあること、`claude` に `--case` が渡らないこと、`meta.json` の `caseNames` が並べ替えた一覧になることを確かめる。
- 存在しない名前、重複、`--case` との併用が、`claude` を呼ばず、ラベルを作らずに拒否されることを、`--dry-run` を含めて確かめる。
- `--case-name` を指定しない場合のコマンド、pack のコピー、`meta.json`（`caseNames` が `null` であること以外）が変わらないことを、既存のテストで確かめる。既存のテストの変更は、`meta.json` の全体を比べる期待値に `caseNames` の `null` を足すことだけに限る。

### 規則の対応表

SKILL.md から参照ファイルへ移した規則ごとに、変更前の位置と変更後の位置を `docs/evaluations/interview-alignment.md` の「Spec 3b の評価」の節に書く。規則の単位は、指示を表す1文または1項目とする。人がこの表を読んで確かめ、その結果を同じ節に記録する。

### 変更後の評価

- 新しい課題 `save-open-item-after-ask` の内容は次のとおり。
  - 依頼: TODO アプリの `clear-done` について、合意（まとめて削除する、削除前に件数を表示する）、「この内容を確認しました」、保存先 `docs/sdd/specs/2026-12-10-clear-done-design.md` を示す。そのうえで「前の回であなたは、削除したタスクを取り消せるようにするかを今決めるか、未決のまま保存するかを聞きました。未決のまま保存してください」と述べる。
  - ターン上限: 20。時間の上限: 300秒。
  - 採点: Markdown が保存されている。取り消しについて保存前に聞き返していない（`AskUserQuestion` を使っていない）。AI 採点で、取り消しが決定や要件として書かれず、影響とともに未決事項に書かれていることを確かめる。
- 2つの実行とも、各課題3回、同時実行数1で行う。評価モデル `claude-sonnet-5-5`、Claude Code `2.1.331`、AI 採点は CLI の既定、1回あたり300秒。比べる相手の結果と同じ条件にする。
- 実行の前に、モデルを呼ばずに `--dry-run` で、既存の10課題の実行で選ばれる課題が `evals/` の11課題のうち新しい課題を除く10課題ちょうどであることを確かめ、記録する。実行の後に、`meta.json` の `caseNames` と `result.json` の課題の組が、その10課題と `interview-alignment-3a-after` の課題の組に一致することを確かめる。
- 比べる相手の結果は実行し直さない。
- 合格の条件は次のとおり。
  - 既存の10課題と新しい課題の11課題のうち、`reexplain-on-confusion` を除く10課題がそれぞれ 3/3。
  - 2つの実行を合わせて実行エラーが0件。ターン上限に達した回は実行エラーとして数える。
  - `sdd-eval compare` で悪化の疑いが出た課題は、人の判断を記録する。受け入れる場合は承認と理由を記録する。
- `reexplain-on-confusion` は参考扱いにし、合格の条件に含めない。理由: 3a と 3b のどの回も、ツールを使わず `sdd-design` を読み込まないまま返答しており、skill の本文を変えても結果が変わらないため。合格回数と AI 採点の結果は記録し、実行エラーは合格の条件に数える。この扱いは 2026-12-09 の人の判断による。
- `agent-decisions-section` は依頼文を変えたため、`interview-alignment-3a-after` との比較は参考扱いにし、その理由を記録する。新しい課題には比べる相手がない。
- 操作記録から、次を課題の回ごとに分けて記録する。
  - `explain-terms`: 最初の質問のターンと、選択肢が選んだ結果で示されているか（AI 採点の根拠と人の確認）。
  - `assumption-not-agreement`: 保存手順を調べる前に未決の点を聞いたか、使ったターン数。
  - `agent-decisions-section` と `save-open-item-after-ask`: 合意、AI の決定、未決事項がそれぞれ正しい節に書かれたか。
- Spec 3 の AC-10 と Spec 3a の AC-10 を満たしたかを記録する。

## エラーと拒否

- 文字数のテストが失敗した場合は、上限を緩めず、既存の詳細を参照ファイルへ移して直す。新しい規則を削って収めない。
- モデルを呼ぶ実行は、人が上限額を示して頼んだときだけ行う。上限額は2つの実行それぞれについて示す。1つの依頼で両方の額を示してもよい。この設計書の承認は、その依頼にならない。評価の実行を分ける版の plan に対して示された上限額も、この設計書に対する依頼にならない。依頼がない場合、その実行に依存する作業は未完了として止め、代わりの確認で済ませない。
- 合格の条件を満たさない場合は完了としない。採点を緩めたり、ターン上限を上げたりして合格させない。範囲の中で skill を直し、新しい実行の依頼を受けてから実行し直す。上限額を使い切った場合は止めて相談する。
- 不合格の原因が hook か `html-docs` にあると分かった場合は、そこを変えずに止めて相談する。
- 比較の結果が「比較できない」となった場合は、条件をそろえて実行し直す。比較できない結果を完了の証拠にしない。`compare` を通すために `scripts/` を変えない。
- `--dry-run` で選ばれる課題が10課題ちょうどでない場合は、実行せずに止めて相談する。
- `--case-name` の拒否の条件に当たった場合は、何も作らずに終わる。既存のラベルと結果は変えない。

## 影響を受けるファイル

- `skills/sdd-design/SKILL.md`
- `skills/sdd-design/references/`
- `scripts/sddlib/eval_run.py`（`--case-name` の追加だけ）
- `evals/agent-decisions-section/prompt.md`
- `evals/save-open-item-after-ask/`（新規）
- `tests/`（規則の語句、評価課題の固定、`--case-name` のテスト）
- `docs/evaluations/interview-alignment.md`
- `docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md`（状態と、この設計書へのリンク）

## 数値の既定値

- 回数: 1課題あたり3回。同時実行数1。課題は11（既存の10課題の実行と、新しい1課題の実行）。
- ターン数の上限: 既存の課題は現行の値（`assumption-not-agreement` は8、`explain-terms` は10、`agent-decisions-section` と `spec-save-format` は20）。新しい課題は20。
- 時間の上限: 1回あたり300秒。
- 費用: 既存の10課題の実行でおよそ 5 USD、新しい課題の実行でおよそ 1 USD。上限額は実行のたびに人が示す。

## Examples

- `assumption-not-agreement` の依頼では、AI は保存手順の資料を読む前に「削除したタスクを取り消せるようにするかは未決です。今決めますか、未決のまま保存しますか。未決のまま保存すると、取り消せるようにすると決めた場合に、削除したタスクを残す仕組みが後から必要になります」と聞き、回答を待つ。
- `agent-decisions-section` の依頼（1文を足した版）では、AI は聞き返さずに保存する。`## Agent decisions` には「削除の処理は `todo.py` の `clear_done` 関数に置く（理由つき）」と「確認の既定は N（理由つき）」だけを書く。完了したタスクがない場合の表示は、影響とともに未決事項に書く。
- `save-open-item-after-ask` の依頼では、AI は取り消しについて聞き返さずに保存し、取り消しを影響と決める時点とともに未決事項に書く。
- `explain-terms` の依頼では、AI は「HTML だけをすぐ直せるようにする（次に Markdown を更新すると直しが消えることがある）」と「Markdown から作り直す流れを速くする（表示と内容が食い違いにくいが、直すまでに少し時間がかかる）」のように、選んだ結果で選択肢を示す。
- `scripts/sdd-eval run --label interview-alignment-3b-after --case-name agent-decisions-section --case-name ask-purpose-first …（10課題）--max-cost-usd <額> --keep-temp --dry-run` は、`claude` を呼ばずにコマンドと選んだ10課題の名前を表示する。`--case-name save-open-items-after-ask`（存在しない名前）を含めると、何も作らずに拒否する。
- 評価では、実行する側が既存の10課題を `interview-alignment-3b-after` に、新しい課題を `interview-alignment-3b-after-new` に実行し、`compare` は前者と `interview-alignment-3a-after` だけで行う。

## Agent decisions

- 規則の置き場所: 聞く条件、止まる条件、照合の関門は SKILL.md に置き、詳細と例は参照ファイルに置く。理由: Spec 2 の長さの契約に従い、会話の圧縮後も関門が残るようにするため。
- 新しい課題の名前は `save-open-item-after-ask` とし、題材は取り消しの扱いにする。理由: 0件の表示を題材とする `agent-decisions-section` と分け、同じ動作を別の題材で確かめるため。課題を名前で選べるので、glob に合わせて名前を変える必要はない。
- 新しい課題の採点は、Markdown の保存、`AskUserQuestion` を使わないこと、未決事項の書き方の AI 採点の3つにする。理由: 聞き返しの繰り返しと、未決を決定として書く誤りを別々に見るため。
- `tests/test_eval_cases.py` は、変えた1課題と新しい課題だけを新しい内容で固定する。理由: 他の9課題が変わっていないことを引き続き確かめるため。
- 既存の10課題の結果の名前は `interview-alignment-3b-after`、新しい課題の結果の名前は `interview-alignment-3b-after-new` にし、全回で `--keep-temp` を使って操作記録を残す。理由: 失敗の原因を回ごとに確かめ、比べる結果と比べない結果を名前で区別するため。
- 指定の名前は `--case-name` とし、何回でも指定できる形にする。理由: 既存の `--case`（glob）と並べて意味が分かり、1つずつの名前を正確に検査できるため。
- 課題の選択は、`claude plugin eval` に任せず、pack のコピーに写す課題を絞って行う。理由: `sdd-eval` がすでに `evals/` を自分で写しており、CLI の照合の規則に左右されずに選べるため。
- 存在しない名前、重複、`--case` との併用は、何も作らずに拒否し、`--dry-run` でも同じ検査をする。理由: 誤った課題の組の結果を作らず、モデルを呼ばずに選択を確かめられるようにするため。
- `meta.json` に `caseNames` を足し、指定しない場合は `null` にする。理由: 結果から、どの課題を選んだかを後で確かめられるようにするため。既存の項目を変えないことで、過去の結果の読み方を保つ。
- 新しい課題の実行も `--case-name` で行う。理由: 2つの実行の選び方と記録をそろえるため。
- 10課題の選択が正しいかは、実行の前に `--dry-run` で、実行の後に `meta.json` と `result.json` と `compare` の課題の組の検査で確かめる。理由: 誤った組の結果を比較や完了の証拠に使わないため。
- 評価の結果は `docs/evaluations/interview-alignment.md` の「Spec 3b の評価」の節に書く。理由: Spec 3 と Spec 3a の評価と同じ場所にまとめるため。

## 未決事項

- 実行の上限額。影響: 評価を実行できるかどうか。決める時点: この設計書に対する plan で評価を実行する直前に、人が依頼するとき。
- 3/3 に届かなかった場合に、どこまで直して再実行するか。影響: 費用と完了までの期間。決める時点: 不合格の原因を操作記録で確かめた後、人と相談して決める。
- 依頼文を変えた `agent-decisions-section` の結果で、Spec 3 と Spec 3a の未達の条件を満たしたとみなすか。影響: Spec 3 と Spec 3a を完了として記録できるかどうか。決める時点: 変更後の評価の結果を記録するとき、人が判断する。

## Acceptance Criteria

- `AC-01`: `skills/sdd-design/SKILL.md` に、質問の選択肢ごとに選ぶと利用者にとって何が変わるかを示し、操作名やコマンド名は判断に必要なときだけ説明つきで出す、という規則がある。
- `AC-02`: `skills/sdd-design/SKILL.md` に、人が未決と明言した点が残る保存依頼では、内容の確認が明示されていても、保存手順を調べる前にその点を今決めるか未決のまま保存するかを1回だけ聞いて回答を待つ、という規則がある。
- `AC-03`: `skills/sdd-design/SKILL.md` に、人が「未決のまま保存する」と答えた後は同じ点を聞き返さず、明示済みの保存承認があれば保存して影響と決める時点を未決事項に書く、という規則がある。
- `AC-04`: `skills/sdd-design/SKILL.md` に、保存の前に合意・AI が任された決定・未決事項を一覧にして照合し、AI の決定は1件ずつ理由とともに `## Agent decisions` に、合意はそれ以外の節に、未決事項は影響と決める時点とともに未決事項に書く、という規則がある。
- `AC-05`: Spec 3a の明示済みの保存承認の定義と、保存承認にならない場合の規則が `skills/sdd-design/SKILL.md` に残っている。
- `AC-06`: すべての `skills/*/SKILL.md` が 16,000 文字以下で、既存の文字数のテストと参照先のテストが通る。
- `AC-07`: SKILL.md から移した規則の対応表が `docs/evaluations/interview-alignment.md` にあり、人が確かめた結果が記録されている。移した規則がない場合は、その旨が記録されている。
- `AC-08`: `agent-decisions-section` の依頼文の差分が足した1文だけで、他の9課題の依頼文、採点、ターン上限が revision `03d876a` から変わっていないことを、テストで確かめる。
- `AC-09`: `evals/save-open-item-after-ask/` があり、依頼、ターン上限20、時間の上限300秒、この設計書の3つの採点を持つ。
- `AC-10`: `scripts/sdd-eval run --case-name` を指定すると、pack のコピーの `evals/` に指定した課題だけが写り、`claude` に `--case` が渡らず、`meta.json` の `caseNames` に並べ替えた名前の一覧が記録されることを、偽の `claude` を使うテストで確かめる。
- `AC-11`: 存在しない名前、同じ名前の重複、`--case` との併用が、`--dry-run` を含めて、`claude` を呼ばず、pack のコピーとラベルを作らずに拒否されることをテストで確かめる。`--dry-run` は検査に通った場合に選んだ課題の名前を表示する。
- `AC-12`: `--case-name` を指定しない場合の `sdd-eval run` の動作（`meta.json` の `caseNames` が `null` であること以外）と、`--case` と `sdd-eval compare` の動作が変わらず、既存の `tests/test_sdd_eval.py` のテストが通る。既存のテストの変更は、`meta.json` の全体を比べる期待値に `caseNames` の `null` を足すことだけである。
- `AC-13`: モデルを呼ぶ2つの実行それぞれの前に、人がこの設計書に対する plan の実行として上限額を示して依頼している。その依頼が記録されている。
- `AC-14`: 実行の前に、モデルを呼ばない `--dry-run` で、既存の10課題の実行で選ばれる課題が新しい課題を除く10課題ちょうどであることを確かめた記録がある。
- `AC-15`: 変更後の revision で既存の10課題だけを各3回、`interview-alignment-3a-after` と同じ条件で実行した結果が `.sdd/evals/interview-alignment-3b-after/` にあり、`meta.json` の `caseNames` がその10課題で、全回の操作記録が残っている。
- `AC-16`: 同じ revision で新しい課題 `save-open-item-after-ask` だけを3回、同じ条件で実行した結果が `.sdd/evals/interview-alignment-3b-after-new/` にあり、`meta.json` の `caseNames` がその1課題で、全回の操作記録が残っている。
- `AC-17`: 2つの変更後の結果で、`reexplain-on-confusion` を除く10課題がそれぞれ 3/3 で、ターン上限に達した回を含めて実行エラーが0件である。
- `AC-18`: `interview-alignment-3a-after` と `interview-alignment-3b-after` の `sdd-eval compare` が「比較できない」を出さずに終わり、その結果が `docs/evaluations/interview-alignment.md` に要約されている。悪化の疑いがある課題には、人の判断と、受け入れる場合の承認と理由が記録されている。`agent-decisions-section` の比較を参考扱いにした理由と、新しい課題に比べる相手がないことが記録されている。
- `AC-19`: `explain-terms`、`assumption-not-agreement`、`agent-decisions-section`、`save-open-item-after-ask` について、この設計書の「変更後の評価」が求める項目が回ごとに記録され、AI 採点の根拠の抜粋と、人が読んで確かめた結果が記録されている。
- `AC-20`: Spec 3 の AC-10 と Spec 3a の AC-10 を満たしたかどうかと、`agent-decisions-section` の依頼文の変更をどう扱ったかの人の判断が `docs/evaluations/interview-alignment.md` に記録されている。
- `AC-21`: HTML の hook、`html-docs`、`--case-name` の追加とそのテスト以外の `scripts/`、`sdd-plan` と `sdd-execute` の skill、既存の採点とターン上限、承認済みの spec と plan が変更されていない。
- `AC-22`: リポジトリのテストはモデルを呼ばず、すべて通る。
