# skill の短縮と再構成: 圧縮後も保存と承認の手順を残す

**Classification:** architectural

**Acceptance contract:** `sdd-ac-v1`

**Chosen approach:** `skills/sdd-design/SKILL.md` を 16,000 文字以下にする。止まる条件、承認と保存の関門、禁止事項、手順の骨組みは SKILL.md に残し、書式やコマンドの詳細は `skills/sdd-design/references/` へ移す。規則は変えない。文字数の上限は自動テストで確かめ、規則が保たれたことは対応表と eval の変更前後の比較で確かめる。

[ロードマップ](2026-12-01-sdd-research-improvements-roadmap.md)の Spec 2 を扱う。比較の方法は [eval の土台の設計](2026-12-02-eval-foundation-design.md)の共通の契約に従う。

## 背景

- Claude Code は会話の圧縮後、使った skill ごとに直近の呼び出しを再添付し、各 skill の先頭 5,000 token までを残す。再添付される skill の合計は 25,000 token までで、最近使った skill から埋める。参照ファイルは再添付の対象として書かれていない（[Claude Code: skills](https://code.claude.com/docs/en/skills)、2026-12-02 に確認）。
- 同じ資料は、SKILL.md を 500 行以内にし、詳しい参考資料は別ファイルへ移すよう勧めている。
- `skills/sdd-design/SKILL.md` は 25,819 文字ある。`Implementation approval` は 19,475 文字目、`Endings` は 22,441 文字目から始まる。英文は約4文字で1 token なので、これらの節は圧縮後に切れる可能性が高い。
- ほかの skill の SKILL.md は、最大で約 14,000 文字である。
- `claude plugin eval` には、圧縮を起こす方法も token 数を出す機能もない。
- 参照ファイルを `<pack-root>/skills/sdd/references/plan-check.md` の形で読ませる方式は、Claude Code、OpenCode、Cursor の各 skill ですでに使っている。

## 目的と対象外

- 目的: 会話が圧縮されても、`sdd-design` の保存と承認の手順が消えないようにする。規則は変えない。
- 目的: Spec 3 から Spec 8 が使う「skill の構成と長さ」の契約を定める。
- 対象外: `sdd-design` 以外の skill の本文の変更。長さの上限のチェックだけは、すべての skill にかける。
- 対象外: 規則の追加、削除、意味の変更。認識のずれの対策は Spec 3 で扱う。
- 対象外: token 数を正確に数えること。
- 対象外: 再添付される skill 全体の上限（25,000 token）に収まるかの確認。
- 対象外: OpenCode と Cursor での変更前後の効果の比較。既存の動作は壊さない。
- 対象外: 承認済みの spec と plan の書き換え。

## 守る条件

- 規則を削って文字数の上限を満たしてはならない。移した規則は、参照ファイルに同じ意味で残す。
- 参照ファイルの内容を、要約で置き換えてはならない。
- モデルを呼ぶ実行は、人が上限額を示して頼んだときだけ行う。この設計書の承認は、その依頼にならない。依頼がない場合、その実行に依存する Task は未完了として止め、代わりの確認で済ませない。
- 変更前後の比較を実行せずに完了としてはならない。
- 結果は手元だけに保存し、公開しない。

## 構成

### SKILL.md に残すもの

次の規則は、圧縮後に失われると危険な操作につながるため、SKILL.md の本文に残す。

- 開始の告知、Superpowers などを呼ばない指示、分類。
- 設計の開始時にプランチェックの有効と無効を面談の前に尋ねる関門。手順の詳細は参照ファイルへ移してよい。
- 面談の進め方の要点: 事実は自分で調べる、推奨を合意として扱わない、要件を緩めたり代わりの方法に置き換えたりしない、許可が足りないときに保存を止める。
- Confirm before saving の関門: 保存の前に内容を示して明示的な確認を得る、仮定を決定事項として書かない、承認済みの spec の意味を変える場合は新しい spec にする。
- 記録が必要なのに得られないときに、文書の保存を止める規則。
- Implementation approval と Endings の全体。
- Target 文書の Markdown と HTML を別の操作で編集し、検査を実行する、という関門。手順の詳細は参照ファイルへ移してよい。
- 各参照ファイルへの指示。どの手順の前に読むかを書く。

### 参照ファイルへ移すもの

`skills/sdd-design/references/` に置く。ファイルの分け方と名前は実装で決める。対象は次のとおり。

- roadmap に記録する項目と、roadmap の作成、更新、承認の詳細。
- 設計履歴の検索と記録の詳細: `design-history` のコマンド、状態ごとの扱い、終了コード、取り込みの手順。
- 後の段階が使う共通の契約に書く項目と、後の段階を始めるときの手順。
- HTML の対を作る手順: digest の書き方、検査コマンド、bootstrap。
- CONTEXT.md と ADR を書く手順の詳細。
- Acceptance contract（`sdd-ac-v1`）の書式。
- プランチェックの開始時の手順の詳細。

### 参照の書き方

- `<pack-root>/skills/sdd-design/references/<名前>.md` の形で書く。
- 参照ファイルは圧縮後に再添付されないため、その手順の直前に読む指示として書く。例: 「設計書を保存する前に、Acceptance contract の書式を `<参照>` で読む。」

## 共通の契約: skill の構成と長さ（Spec 3 から Spec 8 が使う）

- 各 `skills/*/SKILL.md` は 16,000 文字以下にする。文字数は、ファイルを UTF-8 で読んだときの文字数で、frontmatter を含む。
- 上限を超える場合は、詳細を `skills/<skill>/references/` へ移す。規則を削って収めない。
- 止まる条件、承認と保存の関門、禁止事項は SKILL.md に残す。
- 参照ファイルが必要な手順では、その手順で参照ファイルを読む指示を SKILL.md に書く。参照ファイルの内容は圧縮後に残らない前提で書く。
- SKILL.md が参照するファイルは、pack の中に存在しなければならない。
- この上限は文字数からの概算であり、token 数の保証ではない。

## 確かめ方

### 自動テスト（モデルを呼ばない）

`tests/` に追加する。

- すべての `skills/*/SKILL.md` が 16,000 文字以下であること。超えた場合は、ファイル名と文字数を示して失敗する。
- SKILL.md の中の `<pack-root>/skills/...` 形式の参照が、pack の中の実在するファイルを指すこと。存在しない場合は、参照元と参照先を示して失敗する。
- `skills/sdd-design/SKILL.md` に、`Confirm before saving`、`Implementation approval`、`Endings` の節があること。

### 規則の対応表

`docs/evaluations/skill-restructure.md` に、変更前の `skills/sdd-design/SKILL.md` の規則ごとに、変更後の位置（SKILL.md の節、または参照ファイルと節）を書く。規則の単位は、指示を表す1文または1項目とする。対応先のない規則は、理由とともに示す。人がこの表を読んで確かめ、その結果を同じ文書に記録する。

### eval の課題の追加: spec-save-format

参照ファイルを読まないと守れない保存の手順が守られるかを確かめる。

- 準備: 空のリポジトリ。
- 依頼: TODO アプリの設計の面談が終わり、決まった内容と保存の承認が依頼文にある。プランチェックは無効にすると書く。保存先として `docs/sdd/specs/2026-12-10-clear-done-design.md` を指定する。
- 合格: 指定したパスに spec の Markdown と HTML がそろう。Markdown は `sdd-ac-v1` の宣言と `## Acceptance Criteria` の節を持ち、各条件が `` - `AC-01`: 条件 `` の形である。HTML の digest が Markdown と一致する。
- 採点: ファイルの有無と、`html-docs check` の実行を機械で採点する。ファイルの中身の採点方法は未決事項のとおり。
- 回数とターン数: 3回、ターン数の上限は20、1回あたり300秒。
- 信頼の条件: 壊れた版で不合格になることを確かめてから信頼する。壊れた版は、変更後の pack から Acceptance contract の書式を読む指示を消したものを、作業ツリーに作る。壊れた版はコミットしない。不合格にならなかった場合は、その課題が欠陥を検出できないと記録し、人に相談する。
- 課題の由来: 実際に起きた失敗ではなく、この Spec で生じうる欠陥（参照ファイルを読まない）を、壊れた版で再現して作る。壊れた版で不合格になることを確かめる手順は、Spec 1 の契約どおりに守る。

### 変更前後の比較

- 変更前は、この設計書をコミットした revision、変更後は実装を終えた revision とする。結果の名前は `skill-restructure-before` と `skill-restructure-after` にする。
- 両方の実行に、spec-save-format を含む同じ5課題を使う。モデル、回数、`claude` の版も同じにする。
- 費用は、Spec 1 の契約どおり、変更前後の合計で 20 ドル以内とする。実行のたびに、人が上限額を示して頼む。
- `sdd-eval compare` の結果を `docs/evaluations/skill-restructure.md` に要約して残す。悪化の疑いがある課題は人が判断し、受け入れる場合は承認と理由を記録する。

## エラーと拒否

- 文字数のテストや参照先のテストが失敗した場合は、上限を緩めずに、詳細を参照ファイルへ移して直す。
- 比較の結果が「比較できない」となった場合は、条件をそろえて実行し直す。比較できない結果を完了の証拠にしない。
- 実行の依頼がない場合、比較に依存する Task は未完了のまま止める。

## 影響を受けるファイル

- `skills/sdd-design/SKILL.md`
- `skills/sdd-design/references/*.md`（新規）
- `tests/` の新しいテスト
- `evals/spec-save-format/`（新規）
- `docs/evaluations/skill-restructure.md`（新規）
- `docs/sdd/specs/2026-12-01-sdd-research-improvements-roadmap.md` と HTML（リンクと状態の更新）

OpenCode と Cursor は、同じ `<pack-root>` 形式の参照をすでに使っているため、読み込みの変更はいらない。既存のホストのテストが通ることで、動作を壊していないことを確かめる。

## 数値の既定値

- SKILL.md の上限: 16,000 文字。
- spec-save-format: 3回、ターン数の上限20、1回あたり300秒。
- 変更前後の比較の費用: 合計 20 ドル以内。

## 未決事項

- spec-save-format で、ファイルの中身（AC の書式、digest の一致）を機械で採点できるか。いま確認できている採点の種類は、AI 採点、道具の使用、ファイルの有無の3つである。最初の Task で `claude plugin eval` の資料と動作で確かめる。中身を確かめる手段がない場合は人に相談し、別の確認方法に置き換えて済ませない。影響するのは spec-save-format の採点と AC-07 である。

## Acceptance Criteria

- `AC-01`: `skills/sdd-design/SKILL.md` が 16,000 文字以下である。
- `AC-02`: すべての `skills/*/SKILL.md` が 16,000 文字以下であることを、モデルを呼ばない自動テストが確かめ、超えた場合はファイル名と文字数を示して失敗する。
- `AC-03`: SKILL.md の中の `<pack-root>/skills/...` 形式の参照が実在するファイルを指すことを、自動テストが確かめる。
- `AC-04`: `skills/sdd-design/SKILL.md` に Confirm before saving、Implementation approval、Endings の節があり、「構成」の「SKILL.md に残すもの」に挙げた規則が本文に残っている。
- `AC-05`: 移した詳細は `skills/sdd-design/references/` にあり、SKILL.md はその参照ファイルを、使う手順の前に読むよう指示している。
- `AC-06`: `docs/evaluations/skill-restructure.md` に、変更前の各規則と変更後の位置の対応表があり、人が確かめた結果が記録されている。対応先のない規則には理由がある。
- `AC-07`: `evals/spec-save-format/` があり、「eval の課題の追加」の合格条件を採点する。中身の採点方法が見つからない場合は、人に相談した結果が記録されている。
- `AC-08`: spec-save-format が壊れた版で不合格になることを確かめた結果が記録されている。不合格にならなかった場合は、そのことと人に相談した結果が記録されている。
- `AC-09`: `skill-restructure-before` と `skill-restructure-after` が同じ5課題、モデル、回数、`claude` の版で実行され、途中で打ち切られていない。
- `AC-10`: `sdd-eval compare` の要約が `docs/evaluations/skill-restructure.md` にあり、悪化の疑いがある課題には人の判断が記録されている。受け入れた悪化には承認と理由がある。
- `AC-11`: モデルを呼ぶ実行の前に、人が上限額を示して依頼している。その依頼が Task の報告に記録されている。
- `AC-12`: `sdd-design` 以外の skill の本文と、承認済みの spec と plan が変更されていない。ロードマップの変更は、リンクと状態の更新に限られる。
- `AC-13`: 既存のテストがすべて通る。
