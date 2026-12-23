# HTML の保存前の検査（Spec 3d）

**Classification:** architectural

**Acceptance contract:** `sdd-ac-v1`

**Chosen approach:** Spec 3c の評価で失敗した HTML の保存手順を直す。Claude Code の hook が、指紋を最新にする HTML の保存を保存前に検査し、検査に落ちる HTML を保存させない。指紋と見出しの `id` を出す共通コマンド `html-docs prepare` を足す。検査に通った HTML だけの編集を拒否する今のガードは緩めない。

[ロードマップ](2026-12-01-sdd-research-improvements-roadmap.md)の Spec 3d を扱う。出発点は [Spec 3c の評価](../../evaluations/interview-alignment.md#spec-3c-の評価)である。比較の方法は [eval の土台の設計](2026-12-02-eval-foundation-design.md)の共通の契約に、skill の長さは [skill の再構成の設計](2026-12-02-skill-restructure-design.md)の共通の契約に従う。編集の順序は [ADR 0003](../../adr/0003-html-edit-order-and-freshness-gate.md) に従い、変えない。

この設計書で「指紋」は、Markdown の正確な内容から計算した SHA-256 の値（HTML の `sdd-source-digest`）を指す。

## 背景

- Spec 3c は、全11課題がそれぞれ 2/3 以上という合格の条件を2回の評価で満たさず、未達で終了した。最後の評価（revision `732654a`）で届かなかったのは `spec-save-format` の 1/3 だけである。
- `spec-save-format` の1回目は、見出しの `id` の不一致を検査で指摘された。HTML だけの直しは「source digest is already current」で拒否され、Markdown の書き換えを繰り返すうちに20ターンの上限に達した。同じ形の失敗は Spec 3b の評価でも起きた。
- `spec-save-format` の3回目は、指紋の計算と `sdd.css` のコピーを1つのコマンドにまとめて権限で拒否され、HTML を作らずに終えた。
- 今の hook は、HTML の指紋が最新なら、検査に落ちる HTML でも編集を拒否する（`scripts/sddlib/html_policy.py` の `check_edit`）。間違った HTML の保存は止めないため、保存した時点で行き詰まる。複製した checkout で再現した。
- 検査は、見出しごとに決まった `id` を求める。AI が読む `skills/sdd-design/references/target-companions.md` には、`id` の作り方も、指紋を計算するコマンドも書かれていない。
- 既存の HTML 39件は、すべて検査に通る。1件の検査は約0.1秒で終わる。
- 検査の関数 `validate_html` は、保存前の内容を渡して実行できる。
- この checkout では設計履歴の自動記録が有効でない。面談の回答は、会話をもとに照合した。

## 目的と対象外

- 目的: AI が、Markdown に不要な変更を入れずに、検査に通る HTML を保存できる。
- 目的: 検査に落ちる HTML が、指紋が最新の状態で保存されることを防ぐ。
- 目的: 指紋と見出しの `id` を、書く前に1つのコマンドで得られる。
- 目的: 全11課題の評価で効果を確かめ、条件を満たせば Spec 3、3a、3b、3c も完了にする。
- 対象外: HTML の自動作成と、読みやすさの規則（Spec 4）。
- 対象外: OpenCode と Cursor の hook の変更。検査に落ちる HTML を保存した場合の行き詰まりは、この2つでは残る。
- 対象外: シェルのコマンドによる HTML の書き換えを実行時に止めること。コミット前の検査に任せる。
- 対象外: 検査の規則、コミット前の検査、評価課題の依頼文、採点、ターン上限の変更。
- 対象外: 承認済みの spec と plan の書き換え。

## 保存前の検査

Claude Code の `Write`、`Edit`、`MultiEdit` で対象文書の HTML を保存する前に、保存後の内容を組み立てて次の順に判断する。

1. 今の編集順の判断（`check_edit`）を先に行う。拒否なら、今と同じ理由で拒否する。検査に通った保存済みの HTML だけの編集は、ここで拒否される。
2. 保存後の内容を確定できない場合は拒否し、`Write` で全体を書くよう案内する。
3. 保存後の HTML に指紋がない場合、または指紋の形式が正しくない場合は拒否する。
4. 保存後の指紋が今の Markdown と一致しない場合は、検査せずに今と同じく通す。Markdown を直した後、本文を何回かに分けて直し、最後に指紋を更新する手順を残すためである。
5. 保存後の指紋が今の Markdown と一致する場合は、`validate_html` で検査する。落ちたら拒否し、見つかった間違いをすべて返す。

- 拒否の文には、見つかったすべての違反、正しい指紋、`html-docs prepare` の使い方を含める。見出しの違反には、求められる `id` を含める。
- hook は通す場合に「許可」とは答えない。人への通常の権限の確認は今のまま残る。
- 保存後の検査（`PostToolUse`）は今のまま残す。

## 指紋と id を出すコマンド

`python3 <pack-root>/scripts/html-docs prepare <target>.md` を足す。どのホストからも使える。

- 出力は、ほかの `html-docs` のコマンドと同じ JSON にする。対になる HTML のパス、HTML の head に書く指紋の `meta` 要素、見出しの一覧（レベル、文字、`id`）を含める。
- 見出しの `id` は、検査と同じ関数で求める。別の実装を持たない。
- `docs/sdd/assets/sdd.css` がなければ、pack の `assets/sdd.css` を置く。すでにあれば、内容が違っても変えない。置いたかどうかを出力に書く。
- HTML は作らず、書き換えない。Markdown も変えない。
- 対象文書でない場合や Markdown がない場合は、何も置かずに、理由を示して終了コード2で終わる。

## skill の指示

- `skills/sdd-design/references/target-companions.md` の手順1を、`html-docs prepare` を単独のコマンドとして実行し、出力の `meta` 要素と `id` を使う手順に変える。ほかのコマンドとつなげないことも書く。
- 同じファイルに、保存が拒否されたら、返された間違いを直して HTML を保存し直し、Markdown は変えないことを書く。
- 同じファイルに、指紋を最新にする保存は、HTML 全体が完成した状態で行うことを書く。
- `skills/sdd-plan/SKILL.md` の HTML の手順も、同じコマンドを使うように合わせる。
- `README.md` に `prepare` と保存前の検査の説明を足す。

## 構成とデータの流れ

1. AI が Markdown を保存する。
2. AI が `html-docs prepare` を実行し、指紋の `meta` 要素と見出しの `id` を受け取る。
3. AI が HTML を保存しようとする。hook が保存後の内容を組み立て、判断する。
4. 落ちた場合は保存されず、AI は返された間違いを直して3に戻る。
5. 通った場合は保存される。AI は `html-docs check` を実行してからコミットする。

- `scripts/sddlib/html_docs.py` が `prepare` を持つ。
- `adapters/claude/html_docs_hook.py` が保存前の検査を呼ぶ。保存後の内容の組み立ては、`adapters/claude/plan_check_hook.py` の既存の処理と共有する。
- 検査の規則は `scripts/sddlib/html_policy.py` だけが持つ。

## エラーと拒否

- 保存前の検査そのものが失敗した場合は、HTML の保存を拒否し、原因と `html-docs doctor` を案内する。Markdown の編集は止めない。
- シェルなどで、検査に落ちる HTML が指紋の最新の状態で保存されていた場合は、今と同じく HTML だけの編集を拒否する。直すには Markdown の変更が必要である。
- モデルを呼ぶ評価は、人が上限額を示して頼んだときだけ行う。この設計書の承認は、その依頼にならない。依頼がない場合や評価の環境がない場合は未完了として止め、自動テストで代えない。
- 採点を緩める、ターン上限を上げる、課題を外す、のいずれかで合格させない。

## 確かめ方

### 自動テスト（モデルを呼ばない）

- `Write`、`Edit`、`MultiEdit` のそれぞれで、`id` を間違えた HTML の保存が拒否され、ファイルが変わらず、正しい `id` が返ることを確かめる。その後、Markdown を変えずに正しい HTML を保存できることを確かめる。
- 検査に通った HTML だけの編集が、今と同じく拒否されることを確かめる。
- 指紋が古いままの途中の編集が通り、最後に指紋を更新する保存が検査されることを確かめる。
- 指紋がない HTML と、指紋の形式が正しくない HTML の保存が拒否されることを確かめる。
- `prepare` の `id` が検査の求める `id` と一致することを、日本語、記号、同じ見出しの繰り返しで確かめる。`sdd.css` を上書きしないことも確かめる。
- OpenCode と Cursor の既存のテストが、変更なしで通ることを確かめる。

### モデルを呼ぶ評価

- 既存の10課題を `interview-alignment-3d-after`、`save-open-item-after-ask` を `interview-alignment-3d-after-new` のラベルで実行する。各課題3回、同時実行数1、評価モデル `claude-sonnet-5-5`、AI 採点は CLI の既定、1回あたり300秒。全回で `--keep-temp` を使う。
- 前回の結果 `interview-alignment-3c-after` と `interview-alignment-3c-after-new` と、`sdd-eval compare` で比べる。前回の結果が残る人の PC で、同じ版の Claude Code `2.1.331` を使って実行する。
- 実行の前に、モデルを呼ばない `--dry-run` で、選ばれる課題を確かめて記録する。
- 利用枠の上限で止まった回と、費用の上限で AI 採点が飛んだ回は未測定とし、その課題だけを別のラベルで1回ずつ実行し直して差し替える。ターン上限とその他の実行エラーは、不合格の1回に数える。
- 不合格と未測定の回ごとに、原因を操作記録から確かめて記録する。悪化の疑いが出た課題は、人の判断を記録する。受け入れる場合は承認と理由も記録する。
- 結果は `docs/evaluations/interview-alignment.md` の「Spec 3d の評価」の節に書く。

## 合格の条件

- Spec 3d の合格は、次の2つを両方満たすこととする。
  - `spec-save-format`、`agent-decisions-section`、`save-open-item-after-ask` が、それぞれ3回のうち2回以上合格する。
  - この3課題の9回に、次のどれかを原因とする不合格がない。HTML だけの直しの拒否による行き詰まり、見出しの `id` の不一致の直し、指紋の計算か `sdd.css` のコピーの権限での拒否。
- 全11課題がそれぞれ 2/3 以上なら、Spec 3、3a、3b、3c も完了として記録する。Spec 3d が合格しても11課題に届かなければ、Spec 3 から 3c は未達のまま残す。
- Spec 3d の合格の条件に届かない場合は、原因がこの設計書の範囲にあれば1回だけ直し、全11課題をもう1回評価する。2回目も届かなければ、未達として記録して終える。

## ロードマップの更新

- この設計書の保存と同じ変更で、ロードマップの Spec 4 の前に Spec 3d の項を足し、設計順、依存関係の表、次の作業を合わせる。
- 評価の後に、結果に応じて Spec 3d と、条件を満たした場合は Spec 3、3a、3b、3c の状態を直す。次の作業は Spec 4 の設計とする。

## 後の作業と共有する契約

Spec 4 で HTML を別の AI が作る場合も、次の契約を使う。変える場合は Spec 4 の設計書で示す。

- 指紋を最新にする HTML の保存は、検査に通る内容だけが許される。
- 検査に通った HTML だけの編集は拒否される。
- 指紋と見出しの `id` は `html-docs prepare` から得る。

## 影響を受けるファイル

- `scripts/sddlib/html_docs.py`
- `scripts/sddlib/html_policy.py`（見出しの `id` を返す関数の公開だけ。規則は変えない）
- `adapters/claude/html_docs_hook.py`
- `adapters/claude/plan_check_hook.py`（保存後の内容の組み立てを共有する場合だけ。動作は変えない）
- `skills/sdd-design/references/target-companions.md`
- `skills/sdd-plan/SKILL.md`
- `README.md`
- `tests/`
- `docs/evaluations/interview-alignment.md`
- `docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md`

## 数値の既定値

- 合格の条件: 各課題3回のうち2回以上。
- 直しと再評価: 1回まで。
- `skills/*/SKILL.md` の長さ: 16,000 文字以下。
- 評価の費用: 1回の評価で約 6 から 7 USD。前回の記録額は 5.15 USD と 1.03 USD だった。

## Examples

- AI が Markdown を保存し、`html-docs prepare` で指紋と `id` を受け取る。`id` を1か所間違えた HTML を書くと、保存前に拒否され、正しい `id` が返る。AI は直した HTML を保存する。Markdown は変えない。
- 検査に通って保存された HTML だけを AI が編集しようとすると、今と同じく拒否される。
- AI が Markdown の誤字を直した後、HTML の本文を2回に分けて直し、最後に指紋を更新する。途中の2回は通り、最後の保存だけが検査される。
- `sdd.css` がないリポジトリで `html-docs prepare` を実行すると、共通のスタイルシートが置かれる。すでに独自に変えた `sdd.css` がある場合は、そのまま残る。

## Agent decisions

- 指紋を最新にする保存だけを検査する。理由: 本文を何回かに分けて直し、最後に指紋を更新する今の手順を残すため。
- 指紋がない HTML と、指紋の形式が正しくない HTML の保存を拒否する。理由: 保存すると、その後の HTML の編集が拒否され、別の行き詰まりになるため。
- `sdd.css` がなければ `prepare` が置き、既存のファイルは上書きしない。理由: 前回拒否された、指紋の計算とコピーをまとめたコマンドを不要にし、利用者の変更も守るため。
- 共通コマンドの名前を `html-docs prepare` にする。理由: 既存の `html-docs` のコマンドと同じ入口で使え、書く前の準備だと分かるため。
- 評価は前回と同じ10課題と1課題に分ける。理由: `sdd-eval compare` は課題の組が違うと比較できないため。

## 未決事項

- 評価の上限額。影響: モデルを呼ぶ評価を実行できるかどうか。決める時点: 評価の直前に、人が依頼するとき。

## Acceptance Criteria

- `AC-01`: Claude Code の `Write`、`Edit`、`MultiEdit` で、指紋が今の Markdown と一致し、検査に落ちる HTML の保存が、保存前に拒否され、ファイルが変わらない。
- `AC-02`: `AC-01` の拒否の文に、見つかったすべての違反、正しい指紋、`html-docs prepare` の使い方があり、見出しの違反には求められる `id` がある。
- `AC-03`: `AC-01` の拒否の後、Markdown を変えずに、直した HTML を保存できる。
- `AC-04`: 検査に通った保存済みの HTML だけの編集は、今と同じく拒否される。
- `AC-05`: 指紋が今の Markdown と一致しない途中の HTML の編集は、検査に落ちる内容でも今と同じく通る。
- `AC-06`: 指紋がない HTML、指紋の形式が正しくない HTML、保存後の内容を確定できない HTML の保存は拒否される。
- `AC-07`: 保存前の検査そのものが失敗した場合は HTML の保存が拒否され、Markdown の編集は止まらない。
- `AC-08`: `html-docs prepare <target>.md` が、対になる HTML のパス、指紋の `meta` 要素、すべての見出しのレベル、文字、`id` を返し、`id` は検査が求める値と一致する。
- `AC-09`: `html-docs prepare` は、`docs/sdd/assets/sdd.css` がなければ置き、あれば変えない。HTML と Markdown は作らず、変えない。対象文書でない場合や Markdown がない場合は、何も置かずに終了コード2で終わる。
- `AC-10`: `target-companions.md` と `skills/sdd-plan/SKILL.md` が `html-docs prepare` を単独で使う手順を示し、`target-companions.md` が、拒否されたら Markdown を変えずに HTML を直すことと、指紋を最新にする保存は完成した HTML で行うことを示す。
- `AC-11`: リポジトリの自動テストはモデルを呼ばず、すべて通る。すべての `skills/*/SKILL.md` は 16,000 文字以下である。
- `AC-12`: OpenCode と Cursor の hook、検査の規則、コミット前の検査、評価課題の依頼文、採点、ターン上限、承認済みの spec と plan が変更されていない。
- `AC-13`: モデルを呼ぶ実行のそれぞれの前に、人が上限額を示して依頼した記録と、`--dry-run` で課題を確かめた記録がある。
- `AC-14`: 全11課題の各3回の結果と操作記録があり、`sdd-eval compare` の2組が「比較できない」を出さずに終わり、結果が `docs/evaluations/interview-alignment.md` に記録されている。
- `AC-15`: `spec-save-format`、`agent-decisions-section`、`save-open-item-after-ask` がそれぞれ 2/3 以上合格し、「合格の条件」に挙げた3つの原因による不合格が0件である。
- `AC-16`: 不合格と未測定の回ごとの原因、差し替えた回、悪化の疑いに対する人の判断が記録されている。直しと再評価は1回以内である。
- `AC-17`: 全11課題が 2/3 以上の場合だけ Spec 3、3a、3b、3c が完了として記録され、ロードマップの状態と次の作業が評価の結果と一致している。
