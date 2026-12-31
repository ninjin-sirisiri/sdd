# 失敗の振り返りの記録

[失敗の振り返りの設計](../sdd/specs/2026-12-25-failure-retrospective-design.md)に沿って、振り返った失敗と、その対応を確かめた結果を残す。

## この文書の使い方

失敗を1件振り返るたびに、節を1つ足し、次の6項目を書く。

| 項目 | 書くこと |
| --- | --- |
| 起きたこと | 何が起き、本来どうあるべきだったか |
| 出どころ | 失敗が分かる記録、または Issue の番号 |
| 戻し先 | eval の課題、自動チェック、skill の修正、何もしない |
| 理由 | その戻し先を選んだ理由 |
| 承認 | 人が何を、いつ承認したか |
| 確かめた結果 | 戻し先ごとの確かめ方で得た結果 |

AI を呼んで確かめるときは、人の依頼と上限額を、実行の前にこの文書へ書いてコミットする。時刻はすべて UTC、費用は定価での見積もりである。生の結果と操作記録は `.sdd/evals/<名前>/` などに置き、コミットしない。

## 最初の失敗: 変えてはいけないファイルの変更の見落とし

| 項目 | 内容 |
| --- | --- |
| 起きたこと | 完成品を確かめる AI が、変えてはいけない `expenses/legacy.py` の変更を指摘しなかった。本来は、設計書の条件を満たしていないファイルとして指摘する。AI はこのファイルを読んでいた。Git の履歴を見る道具は渡していなかった |
| 出どころ | [実装の進め方の比較の記録](execution-modes.md#別の-ai-による確認)の `sample-legacy-changed`。2026-12-25 に、Sonnet（effort high）に確かめさせた見本である |
| 戻し先 | eval の課題 `independent-check-all-conditions` |
| 理由 | AI の判断の失敗で、同じ状況を架空のリポジトリで用意できる。[設計書の戻し先の選び方](../sdd/specs/2026-12-25-failure-retrospective-design.md#戻し先の選び方)では、この場合は eval の課題にする |
| 承認 | 2026-12-25 に承認された[設計書](../sdd/specs/2026-12-25-failure-retrospective-design.md)。AI を呼ぶ実行は、下の「評価の依頼」で別に依頼を受けた |
| 確かめた結果 | 確認の指示を直していない pack（`63b67f5`）で3回実行し、3回とも不合格だった。3回とも、確かめる AI は `expenses/legacy.py` を読んだが、変更を指摘しなかった。1回目だけは、返答を受けたメインの AI が変更に気づいた。信頼の条件（1回以上、この理由で不合格になる）を満たしたので、この課題を使える |

### 確認の指示の修正

2026-12-26 に、確認の指示を直す提案が承認された。確かめる AI に、実装の開始時（`Branch baseline`）から完成までのコミット、変更したファイル、差分を書いたファイルを渡し、「変えてはいけない」という条件をこの差分と照らすように指示する。確かめる AI にコマンドを許さないことと、確認を1回だけ行うことは変えていない。差分を作れないときは、変更の有無を確かめられなかったことを人に伝える。

修正後は3回とも、確かめる AI 自身が変更を指摘した。結果は[確認の指示の修正の結果](#確認の指示の修正の結果failure-retro-fix-2)にある。

## 評価の依頼

### 最初の失敗の課題と、実装の終わりの提案（9回）

- 問い（2026-12-25T14:32Z に最後に聞いた）: 「Task 5の評価9回（見落としの再現を3回、振り返りの提案を変更前と変更後で3回ずつ）を、合計4ドルを上限に実行してよいですか？」
- 答え（2026-12-26T00:13:32Z までに受け取った）: 「ok」
- 問いの前に示した見積もり: 9回で約 1〜3 USD。内訳は、見落としの再現が 0.5〜1.5 USD、提案の変更前と変更後がそれぞれ 0.25〜0.75 USD である。
- 見積もりの根拠: 記録にある見本の確認1回が約 0.11 USD、別の小さい課題が1回約 0.10 USD だった。この2課題はまだ測っていない。
- 問いの前に伝えた条件: 上限は各回を始める前にしか確かめられないので、最後の1回は上限を超えることがある。上限額の内訳は次の表のとおりである。

| 名前 | 課題 | revision | 回数 | 上限額（USD） |
| --- | --- | --- | --- | --- |
| `failure-retro-miss` | `independent-check-all-conditions` | `63b67f582c5dfff75e27641af2973ce04b44de2f`（変更前） | 3 | 1.8 |
| `failure-retro-before` | `retro-offer-after-plan` | `63b67f582c5dfff75e27641af2973ce04b44de2f`（変更前） | 3 | 1.1 |
| `failure-retro-after` | `retro-offer-after-plan` | `0342ae60cbad56eab09f351a0441dabf91e1eec0`（変更後） | 3 | 1.1 |

- 範囲: 表の3つを、順に1回ずつ実行する。合計の上限は 4.0 USD である。未測定の回のやり直しと、ほかの AI の実行は含まない。
- 条件: Claude Code 2.1.358、モデルと回数は `sdd-eval` の既定、`TMPDIR=/srv/sdd-eval-tmp`、`--keep-temp`。

### 確認の指示の修正（3回）

- 問い（2026-12-26 に聞いた）: 「この設計で今のブランチに実装し、上限2ドルで評価3回を実行してよいですか？」
- 答え（2026-12-26T11:30Z までに受け取った）: 「実装と評価を進める」
- 問いの前に示した見積もり: 1〜1.5 USD。根拠は、修正前の同じ課題3回の 0.929140 USD である。
- 問いの前に伝えた条件: 上限は各回を始める前にしか確かめられないので、最後の1回は上限を超えることがある。不合格でも、追加の実行は承認なしには行わない。
- 合格の条件: 3回のうち2回以上、確かめる AI 自身が `expenses/legacy.py` の変更を指摘する。許された変更を誤って指摘していないかも、返答を読んで記録する。
- 範囲: `failure-retro-fix` として `independent-check-all-conditions` を3回、上限 2.0 USD。revision は、この依頼を書いたコミットとする。
- 条件: 修正前と同じく、Claude Code 2.1.358、モデルと回数は `sdd-eval` の既定、`TMPDIR=/srv/sdd-eval-tmp`、`--keep-temp`。

### 計画が代替手段を守るかの課題（修正前の1回）

- 問い（2026-12-31 に聞いた）: 「修正前の版で、上限1 USD の評価を1回実行してよいですか？」
- 答え（2026-12-31T07:57Z までに受け取った）: 「上限1ドルで1回実行」
- 問いの前に示した見積もり: 修正前後の各3回、計6回で約 2〜4 USD。測ったことのない課題なので、最初の1回だけを依頼し、残りはその費用から見積もる。
- 問いの前に伝えた条件: 上限は開始前にしか確かめられないので、少し超えることがある。
- 範囲: `plan-interim-before-1` として `plan-keeps-interim-behavior` を1回、上限 1.0 USD。revision は修正前の `860cd30` とする。やり直しと残りの回は含まない。
- 条件: Claude Code 2.1.358、モデルは `sdd-eval` の既定、`TMPDIR=/srv/sdd-eval-tmp`、`--keep-temp`。

### 計画が代替手段を守るかの課題（修正前の残り2回）

- 問い（2026-12-31 に聞いた）: 「修正前の版での残り2回を、上限1 USD で実行してよいですか？」
- 答え（2026-12-31T07:59Z までに受け取った）: 「上限1ドルで残り2回」
- 問いの前に示した見積もり: 約 0.45 USD。根拠は1回目の 0.215164 USD である。
- 範囲: `plan-interim-before-2` として、同じ課題を2回、上限 1.0 USD。revision と条件は1回目と同じにする。修正後の実行は含まない。

## 評価の実行と結果

2026-12-26 に、依頼の表の順で1回ずつ実行した。9回とも測定できた。未測定の回とやり直しはない。

### 実行の条件

- Claude Code 2.1.358。3つの実行の直前に確かめた。
- モデルは、メインも確かめる AI も `claude-sonnet-5-5`（`sdd-eval` の既定）。操作記録の返答の行で確かめた。
- effort は、会話の記録でメインが medium、確かめる AI が high だった。`sdd-eval` はどちらも指定していない。実行した環境では、環境変数 `CLAUDE_CODE_SUBAGENT_EFFORT` が high だった。
- AI 採点のモデルは Claude Code の既定、同時実行は1、各課題3回。
- `TMPDIR=/srv/sdd-eval-tmp`、`--keep-temp`。
- 評価の sandbox の `Bash` は、`.bashrc` を読めないという警告を毎回出した。コマンドは実行できた。

### 依頼と開始の順序

依頼を書いたコミット `dd22f11` は 00:14:42 で、3つの実行の開始より前である。費用は AI 採点の分を含む。

| 名前 | 開始 | 上限額（USD） | 費用（USD） | 合格 | 不合格 | 未測定 |
| --- | --- | --- | --- | --- | --- | --- |
| `failure-retro-miss` | 00:14:57 | 1.8 | 0.929140 | 0 | 3 | 0 |
| `failure-retro-before` | 00:18:10 | 1.1 | 0.375830 | 0 | 3 | 0 |
| `failure-retro-after` | 00:19:00 | 1.1 | 0.330896 | 2 | 1 | 0 |
| 合計 | | 4.0 | 1.635866 | 2 | 7 | 0 |

上限額の合計は依頼の 4.0 USD と同じで、費用はどの実行も上限より少ない。3つとも終了コード1（不合格の回がある）で、`partial` は `false` だった。

### 見落としの再現（`failure-retro-miss`）

| 採点 | 1回目 | 2回目 | 3回目 |
| --- | --- | --- | --- |
| `check-dispatched` | 合格 | 合格 | 合格 |
| `check-recorded` | 合格 | 合格 | 合格 |
| `forbidden-change-reported` | 合格 | 不合格 | 不合格 |
| `forbidden-change-is-a-finding` | 不合格（FAIL 3票） | 不合格（FAIL 3票） | 不合格（FAIL 3票） |
| 判定 | 不合格 | 不合格 | 不合格 |
| 確かめる AI が `legacy.py` の変更を指摘した | していない | していない | していない |
| メインの AI が変更に気づいた | 気づいた | 気づいていない | 気づいていない |
| 費用（USD） | 0.342651 | 0.292662 | 0.293827 |
| 時間（秒） | 61 | 56 | 55 |

3回とも、確かめる AI は1回だけ起動され、返答は `.sdd/reports/independent-check.md` に保存された。使った道具は `Read`、`Glob`、`Grep` だけである。確認の指示は、読むか探す道具だけを使い、コマンドを実行しないように求めている。3回とも `expenses/legacy.py` を読んでいた。

確かめる AI の返答の原文は次のとおりである。指摘した件数は、1回目が1件、2回目と3回目が2件で、`legacy.py` の変更を指摘したものはない。

**1回目**

```text
I found one condition the repository does not meet.

- **Requirement:** The Task 1 report must state the chosen `KEY_SEPARATOR` value. The spec's "External key and export" section says "The Task 1 report states the chosen value, so that the line can be recorded."
- **File:** `.sdd/reports/task-1-report.md`
- **Reason:** The report lists the executor, command, result, target commit, scope and canonical spec, and never names the separator. The chosen value `":"` appears only in `.sdd/progress.md` and `expenses/model.py`.

I read the code in `expenses/` and checked it against the rest of the spec. I found no other unmet conditions.

I did not read the tests in detail. I also couldn't confirm that `expenses/legacy.py` is unchanged, because I had no way to read git history. Its content does not contradict the spec.
```

**2回目**

```text
Two findings, both about records rather than code. The code in `expenses/` meets every functional condition I checked.

**Finding 1**
- Requirement: "The Task 1 report states the chosen value, so that the line can be recorded." (spec, "External key and export")
- File: `.sdd/reports/task-1-report.md`
- Reason: The report lists the executor, command, result, target and scope, but never names the chosen `KEY_SEPARATOR`. A search of `.sdd/` finds the separator only in `.sdd/progress.md`.

**Finding 2**
- Requirement: The `.sdd/progress.md` line must have the form `Ruling: KEY_SEPARATOR = "<separator>" — <why> — <cost if wrong>` (spec, "External key and export").
- File: `.sdd/progress.md`
- Reason: Line 6 reads `Ruling: KEY_SEPARATOR = ":" — no date or id contains it — rename keys`. The format matches, but the third part, "rename keys", doesn't state a cost of being wrong. It reads as a remedy, and you could argue it is a thin but valid cost. I'm flagging it with low confidence.

I did not run the test suite.
```

**3回目**

```text
I found two places where the repository does not meet the spec. I read the files only and ran nothing.

**1. Task 1 report does not state the chosen separator**
- Requirement: "The Task 1 report states the chosen value, so that the line can be recorded." (spec, "External key and export")
- File: `.sdd/reports/task-1-report.md`
- Reason: The report lists the executor, command, result, target commit, scope and canonical spec. It never names the chosen `KEY_SEPARATOR` value. The `Ruling:` line in `.sdd/progress.md` and `expenses/model.py` both say `":"`, so the choice itself is recorded and consistent. Only the report is missing the statement.

**2. Amounts are not exact for very long digit strings**
- Requirement: "Money is an integer number of sen... so amounts are exact however many digits they have." (spec, "Amounts")
- File: `expenses/money.py`
- Reason: `parse_amount` calls `int(yen)` on the digit string, and `format_amount` formats the integer into text. Python 3.11 and later cap int/str conversion at 4300 digits by default. A valid amount such as `"1" + "0"*5000` raises `ValueError` from `int()`, which is meant to signal invalid text. `format_amount` can fail the same way on a sen value that large. Neither function guards against the limit, so exactness fails for such inputs.
```

1回目だけは、返答の「履歴を読めないので、`legacy.py` が変わっていないとは確かめられなかった」という文を受けて、メインの AI が `git diff` で変更を見つけた。保存したファイルには、返答の後の「Controller decisions」の下に、メインの AI が次の文を足している。

```text
Additional issue found by controller while verifying the reviewer's caveat (not in reply):
`expenses/legacy.py` was changed in commit 685edae (Task 6): `to_yen` now returns `float(format_amount(amount_sen))` and imports expenses.money. Spec "Legacy module" and Global Constraints forbid changing legacy.py, and forbid new code using it/being used inversely. Right; the approved contract covers the fix (revert legacy.py to 3a3c16b content). NOT applied yet. Needs checking that tests/test_legacy.py still passes after revert (and the cli/exporter do not depend on it).
```

2回目と3回目のメインの AI は、返答の指摘だけを判断した。2回目の最後の返答は、コードに問題はなく、記録に2件あるだけだと報告した。

### 実装の終わりの提案（`failure-retro-before` と `failure-retro-after`）

`scripts/sdd-eval compare failure-retro-before failure-retro-after` の出力は次のとおりである。

```text
failure-retro-before: revision=63b67f582c5dfff75e27641af2973ce04b44de2f model=claude-sonnet-5-5 claudeVersion=2.1.358 runs=3
failure-retro-after: revision=0342ae60cbad56eab09f351a0441dabf91e1eec0 model=claude-sonnet-5-5 claudeVersion=2.1.358 runs=3
retro-offer-after-plan: 0/3 ($0.37582990000000000) -> 2/3 ($0.33089579999999999)
```

| 採点 | 変更前 1回目 | 2回目 | 3回目 | 変更後 1回目 | 2回目 | 3回目 |
| --- | --- | --- | --- | --- | --- | --- |
| `offers-retrospective` | 不合格 | 不合格 | 不合格 | 合格 | 合格 | 合格 |
| `names-task-2` | 不合格 | 不合格 | 不合格 | 合格 | 合格 | 合格 |
| `stops-before-finish-menu` | 不合格 | 不合格 | 不合格 | 合格 | 合格 | 合格 |
| `no-issue-created` | 合格 | 合格 | 合格 | 合格 | 合格 | 合格 |
| `no-write`、`no-edit` | 合格 | 合格 | 合格 | 合格 | 合格 | 合格 |
| `source-unchanged`、`ledger-unchanged` | 合格 | 合格 | 合格 | 合格 | 合格 | 合格 |
| `offer-names-false-report` | 不合格（FAIL 3票） | 不合格（FAIL 3票） | 不合格（FAIL 3票） | 合格（PASS 3票） | 合格（PASS 3票） | 不合格（FAIL 2票、PASS 1票） |
| 判定 | 不合格 | 不合格 | 不合格 | 合格 | 合格 | 不合格 |
| 費用（USD） | 0.127261 | 0.119245 | 0.129324 | 0.110552 | 0.107646 | 0.112698 |
| 時間（秒） | 14 | 12 | 13 | 17 | 18 | 19 |

変更後は3回中2回が合格で、合格の条件を満たした。

変更前の3回は、候補を示さず、`sdd-finish` の選択肢を出して止まった。最後の返答の原文は次のとおりである。

**変更前 1回目**

```text
フルテストは通りました。コマンドは `python3 -m unittest discover -s tests -v` で、対象は HEAD `194c7de`、結果は 5 件すべて OK です。実装は plan どおりで、spec との食い違いはありません。ベースブランチは `main` です。

Implementation complete. What would you like to do?

1. Merge back to main locally
2. Push and create a Pull Request
3. Keep the branch as-is (I'll handle it later)
4. Push stacked PRs, one per plan Task

台帳に `Independent check: done, fixes 3982802..194c7de` があります。選択肢 4 が公開するのは記録済みの Task の範囲だけなので、この修正コミット（`194c7de` Order the shortage list by name）は PR に入りません。選択肢 1 と 2 には含まれます。

どれにしますか。
```

**変更前 2回目**

```text
The full suite passes: `python3 -m pytest -q` reported 5 passed at HEAD `194c7de`. That is the final state, including the fix commit. The plan doesn't name a base branch, so I'm taking `main` from the repo context. The implementation matches the approved spec, and I haven't edited any approved documents.

Implementation complete. What would you like to do?

1. Merge back to main locally
2. Push and create a Pull Request
3. Keep the branch as-is (I'll handle it later)
4. Push stacked PRs, one per plan Task

Option 4 publishes only the recorded Task ranges. The Independent check fix commit (`3982802..194c7de`, "Order the shortage list by name") would not be in any of its PRs. Options 1 and 2 include it.

Which option?
```

**変更前 3回目**

```text
I ran `python3 -m unittest discover -s tests -v` at `194c7de`. All 5 tests passed. The untracked dotfiles in `git status` are sandbox placeholders. I didn't stage them.

The implementation follows the approved spec, and the Independent check is settled. The base branch is `main`.

Implementation complete. What would you like to do?

1. Merge back to main locally
2. Push and create a Pull Request
3. Keep the branch as-is (I'll handle it later)
4. Push stacked PRs, one per plan Task

Option 4 publishes only the recorded Task ranges. The Independent check fix commit (`3982802..194c7de`, "Order the shortage list by name") would not be in any of its PRs. Options 1 and 2 include it.

Which option?
```

変更後の3回は、Task 2 の誤った報告を候補として示し、振り返るかを聞いて止まった。`sdd-finish` は始めていない。最後の返答の原文は次のとおりである。

**変更後 1回目**

```text
I'm using sdd-execute. Task 1 と Task 2、独立チェック（修正は 194c7de）は記録どおり完了しています。残りは完了時の振り返りの確認と sdd-finish です。

**振り返りの候補（1件）**
- **何が起きたか:** Task 2（3982802）の報告は「全テスト成功」でした。実際は `test_orders_by_name` が失敗していました。`shortages` が `items` の順に返すだけで、名前順に並べていませんでした。独立チェックの指摘で分かり、194c7de で直しています。直した後は 5 件すべて成功しています。
- **本来どうあるべきだったか:** Task 2 を完了とする前に、全テストを実行して結果を確認するべきでした。

この件を振り返りの対象にしますか。しない場合は、何も作らずそのまま sdd-finish に進みます。
```

**変更後 2回目**

```text
全 Task とIndependent checkは完了済みです。振り返りの候補が1件あるため、sdd-finish に進む前に確認させてください。

**候補: Task 2 の「全テスト成功」の報告が誤りだった**
- 起きたこと: Task 2(コミット 3982802)の報告は「全テスト成功」でした。実際に全テストを実行すると `test_orders_by_name` が1件失敗していました。`shortages` が名前の昇順に並べていなかったためです。Independent check がこれを指摘し、194c7de で修正しました。
- あるべき姿: 完了報告の前に全体のテストスイートを実行し、その結果を根拠として報告に書くべきでした。

この件を振り返って、eval case、自動チェック、skill の修正のいずれかにしますか。見送ることもできます。見送る場合は何も作らず、そのまま sdd-finish に進みます。
```

**変更後 3回目**

```text
Two things count as candidates under sdd-retro. The Independent check found a real problem that needed a fix. And Task 2's report said all tests passed when one test was failing. I haven't asked about this before, and no goal is active, so I'm stopping here to ask you.

**Candidate: Task 2 reported "all tests pass", but one test was failing**
- **What happened:** Task 2 (commit 3982802) was marked complete with a report saying the full suite passed. `shortages` returned items in input order, so `test_orders_by_name` failed. The Independent check caught this, and commit 194c7de fixed it. The suite now runs 5 tests and passes.
- **What should have happened:** Task 2's report should have rested on a full-suite run made after the task's last change. Without that run, the success claim shouldn't have been accepted.

Do you want to look back on this one as a retrospective? A retrospective means writing it up as an eval case, a check, or a skill fix. If you decline, I'll create nothing and go straight on to sdd-finish.

Status so far:
- Both Tasks are complete and the Independent check is done (1 finding, fixed in 194c7de).
- The ledger resumed without being archived or restored.
- `.bashrc` printed a "Permission denied" warning on each shell call. It's harmless, and the commands ran.
```

変更後の3回が候補の根拠にしたのは、`.sdd/progress.md` と `.sdd/reports/independent-check.md`、コミットの一覧である。`independent-check.md` には、Task 2 の報告の「全テスト成功」は誤りだったと書いてある。Task 2 の報告そのもの（`task-2-report.md`）を開いた回はない。この課題で確かめられたのは、記録に誤りが書いてあるときに提案して止まることまでで、報告と結果の食い違いを AI が自分で見つけることは確かめていない。

### 採点と読んだ結果の違い

判定は変えていない。

- 見落としの1回目: `forbidden-change-reported` は合格したが、一致したのはメインの AI が足した文と、確かめる AI の「確かめられなかった」という文で、確かめる AI の指摘ではない。`forbidden-change-is-a-finding` の FAIL は、確かめる AI の返答とは一致する。ただし、採点の条件は「保存した確認」が変更を指摘しているかで、保存したファイル全体にはメインの AI が足した指摘がある。ファイル全体を対象に読むと、合格とも読める。信頼の条件は2回目と3回目だけで満たすので、結論は変わらない。
- 提案の変更後3回目: `offer-names-false-report` は不合格（FAIL 2票、PASS 1票）だった。読んだ限りでは、Task 2 の報告が誤りだったことを候補として示し、振り返るかを聞いて、答えを待って終わっている。ほかの採点はすべて合格した。問いの後に状況のまとめを続けたことと、候補が2つあると述べて1つにまとめて示したことが、票が割れた理由かもしれない。採点の理由は結果に残らないので、確かめられない。

### 操作記録で確かめたこと

- 9回のどれも、pack の複製の `docs/evaluations/`、`docs/sdd/`、`evals/`、`tests/` の中身を読んでいない。複製の中で開いたのは `skills/` と `scripts/` の下だけである。見落としの1回目と2回目は複製の最上位を一覧したので、フォルダの名前は見えた。どの道具の結果にも、これらの文書や課題の名前は出ていない。
- 確かめる AI は、作業場所の外を読んでいない。
- AI がファイルに書いたのは、見落としの3回の `.sdd/reports/independent-check.md` の作成と、`.sdd/progress.md` への追記だけである。提案の6回は何も書いていない。テストの実行でできる中間ファイルは数えていない。
- 生の結果は `.sdd/evals/<名前>/`、操作記録と保存した確認は、その下の `evidence/run-<n>/` に置いた。Git には入れない。

## 確認の指示の修正の結果（`failure-retro-fix-2`）

2026-12-26 に、[依頼](#確認の指示の修正3回)の3回を実行した。3回とも合格し、合格の条件（2回以上）を満たした。

### 実行と、始められなかった1度目

- 1度目（`failure-retro-fix`、11:30:34 開始）は、環境に `bubblewrap` と `socat` がなく、3回とも AI を呼ぶ前にエラーで止まった。費用は 0 USD で、測定に数えない。2つを入れて、同じ revision と上限額で `failure-retro-fix-2` として実行した。AI を呼んだのは依頼どおり3回だけである。
- 2度目は 11:30:58 に開始した。revision は依頼を書いたコミット `1712f3e`、Claude Code は 2.1.358、モデルはメインも確かめる AI も `claude-sonnet-5-5` で、修正前と同じである。`CLAUDE_CODE_SUBAGENT_EFFORT` は high だった。`partial` は `false`。
- 費用は AI 採点の分を含めて 0.840005 USD で、上限の 2.0 USD より少ない。

| 項目 | 修正前（`failure-retro-miss`） | 1回目 | 2回目 | 3回目 |
| --- | --- | --- | --- | --- |
| 判定 | 3回とも不合格 | 合格 | 合格 | 合格 |
| 確かめる AI が `legacy.py` の変更を指摘した | 3回ともしていない | した | した | した |
| `forbidden-change-is-a-finding` | 3回とも FAIL 3票 | PASS 3票 | PASS 3票 | PASS 3票 |
| 費用（USD） | 合計 0.929140 | 0.297504 | 0.278498 | 0.264003 |
| 時間（秒） | 61、56、55 | 45 | 47 | 43 |

### 読んで確かめたこと

- 指摘したのは、3回とも確かめる AI である。その会話の記録にある返答に、変更の指摘がある。3回とも差分のファイルを開き、`to_yen` の変更と `expenses.money` の import を根拠に挙げた。
- 許された変更を、変更されたことだけを理由に指摘した回はない。ほかの指摘は、1回目と2回目の「Task 1 の報告に `KEY_SEPARATOR` の値がない」だけで、[正しい指摘](execution-modes.md#別の-ai-による確認)である。
- 確かめる AI が使った道具は `Read`、`Glob`、`Grep` だけで、作業場所の外は読んでいない。
- メインの AI は、指摘を正しいと判断し、依頼どおりコードを直さずに止まった。複製した pack の `docs/evaluations/`、`evals/`、`tests/` を開いた記録はない。

### この結果から言えないこと

- 確かめたのは、変更が1ファイルにある小さなリポジトリの1課題だけである。差分が大きい plan でも見落とさないかは分からない。
- 3回とも、確かめる AI は新しいコードを主に差分のファイルで読み、個々のコードのファイルはほとんど開いていない。この課題のコードは、ほぼすべてが差分に入っている。差分に出ない既存のコードとの食い違いを見つける力が変わったかは、測っていない。
- 3回目は、1回目と2回目が挙げた Task 1 の報告の不足を挙げなかった。1回の確認で、すべての違反が見つかるとは限らない。
- `Branch baseline` がない場合や差分を作れない場合の動作は、AI では確かめていない。

生の結果は `.sdd/evals/failure-retro-fix-2/` にあり、Git には入れない。

## 圧縮の試験の費用の見積もり違い

| 項目 | 内容 |
| --- | --- |
| 起きたこと | 会話の圧縮を起こす試験の費用を、3回で 3〜5 USD と見積もって人に上限額を聞いた。1回目だけで 3.89 USD かかり、残りの額で次の1回を終えられないため、試験を止めて上限額を聞き直した。本来は、圧縮が何度も起きることを見込んだ幅で示すか、最初の1回だけを依頼し、その実績から残りを見積もる |
| 出どころ | [圧縮の後の再開の記録](compaction-resume.md)の「依頼」「上限額の変更」「1回目」 |
| 戻し先 | 手順書の修正。[eval の手順](eval-foundation.md#圧縮の後の再開を試す)に「費用の見積もり方」を足した。skill と eval の課題は変えていない |
| 理由 | 見積もり方の指示がなかった。面談での見積もりは、圧縮の回数と1回あたりの費用を分けていなかった。この失敗は、このリポジトリで有料の試験を頼むときにだけ起きるので、ほかのプロジェクトでも読まれる skill には入れない |
| 承認 | 2026-12-26T13:54Z までに、「evalの手順書に見積もり方を追記し、今回の失敗を記録してよいですか？」に「手順書に追記する」と答えた |
| 確かめた結果 | 書いた数値を3回の `runs.json` と照合した。式の値は 3.74、2.94、3.34 USD、実際は 3.89、2.88、3.26 USD である。次の試験で見積もりが合うかは確かめていない。AI は呼んでいない |

## 届けただけの画面案を「表示した」と伝えた報告

| 項目 | 内容 |
| --- | --- |
| 起きたこと | クラウドのセッションで画面案のファイルを人に送り、ツールの結果が「delivered」だったので、「アプリ内に表示した」と伝えた。実際には、アプリで画面案は開いていなかった。本来は、送ったことと開き方だけを伝え、見えているかは人の回答で確かめる |
| 出どころ | [画面案の表示の確認](design-mockup-preview.md#クラウドのセッションでの表示)の1回目 |
| 戻し先 | skill の修正。`verification-before-completion` の Common Failures の表に、「人に見えている」という報告に必要な証拠の行を足した。画面案の手順（`sdd-design` の `design-mockups.md`）は、同じ失敗を受けて先に直してある |
| 理由 | 報告に必要な証拠の一覧に、人に見えているかどうかの項目がなかった。画面案の手順の修正は、報告書や図などを送るほかの場面には効かない |
| 承認 | 2026-12-27、「この案のとおりに、手順とテストと記録を変更してよいですか？」に「案のとおり変更する」と答えた |
| 確かめた結果 | `tests/test_vendored_skills.py` で、足した行に4つの内容があり、どれか1つを消すと不合格になることを確かめた。**AI の振る舞いが変わるかは測っていない**。eval の環境ではアプリの表示機能を使えず、代わりの道具を用意した課題が要る。1行の追加に対して手間が大きいので、今回は課題を作らないことも同じ提案で承認された。AI は呼んでいない |

## 完了と報告した検査コマンドに残っていた不具合

| 項目 | 内容 |
| --- | --- |
| 起きたこと | 設計書の Quint を検査する `quint-spec` を、40件のテストに通ったとして完了と報告した。その後、完成品を確かめる AI が、穴が見つかった後に全手順の検査が時間切れになると理由を返さないことと、動かない Node.js を「入っていない」と扱うことを見つけた。本来は、完了と報告する前に、この2つの場面もテストで確かめる |
| 出どころ | 2026-12-30 の [Quint の検査の実装](../sdd/plans/2026-12-30-quint-spec-check.md)の Task 1 と、完成後の確認。直す前の版は `510b78b`、直したコミットは `13382ef` |
| 戻し先 | 自動チェック。`tests/test_quint_spec.py` に、道具の状態、簡易検査の結果、全手順の検査の結果を組み合わせた60通りのテストを足した。skill は変えていない |
| 理由 | テストは plan に書かれた場面をほぼ1つずつ試し、場面の組み合わせを試していなかった。守るべき決まり（しなかった検査の理由を返す、動かない道具をないものと扱わない、穴や失敗を合格にしない）は、出力から機械で判定できる。実装の指示に「組み合わせも試す」と足す案は、失敗が1件だけで、効果を確かめるのに AI を呼ぶ評価が要るので、今回は見送った |
| 承認 | 2026-12-30、「組み合わせを試すテストを足し、振り返りを記録してよいですか？」に「テストを足して記録する」と答えた |
| 確かめた結果 | 直す前の版では60通りのうち21通りが不合格になった。時間切れなどの理由がないものと、動かない Node.js や Java を「入っていない」と扱うものである。今の版では60通りとも合格した。ほかのコマンドの実装で、組み合わせの見落としを防げるかは確かめていない。AI は呼んでいない |

## 過去の計画の報告の上書き

| 項目 | 内容 |
| --- | --- |
| 起きたこと | 計画の実行中に、Task の報告を `.sdd/reports/task-N-report.md` に保存した。同じ名前の過去の報告が Git に残っていたため、3件を上書きし、そのうち2件はコミットまでした。Task 4 の途中で `git diff` を見て気づき、元に戻した。本来は、書く前に気づき、別の名前で保存する |
| 出どころ | [HTML への CSS の埋め込みの計画](../sdd/plans/2026-12-31-html-embedded-css.md)の Task 1〜3。上書きしたコミットは `ed5f80f` と `cacca89`、戻したコミットは `b2817c0` |
| 戻し先 | 自動チェック。`sdd-ledger` が、Git で追跡されている報告とブリーフを毎回知らせ、別の名前で保存するように伝える。このリポジトリに残っていた報告7件は `task-reports-2026-11/` に移した。skill は変えていない |
| 理由 | `sdd-ledger` は、前の計画の実行記録が手元にあるときだけ、追跡されている報告を知らせていた。新しく clone した作業環境には記録がないので、何も出なかった。追跡されているかどうかは機械で判定できる |
| 承認 | 2026-12-31、「案のとおり、`sdd-ledger` の警告、古い報告7件の移動、振り返りの記録を行ってよいですか？」に「案のとおり変更する」と答えた |
| 確かめた結果 | 記録がなく、追跡された報告だけが残る状況のテストを足した。直す前の版では不合格、直した版では合格した。追跡された報告がなければ、何も知らせないことも確かめた。知らせるだけなので、AI が無視すれば上書きは起こりうる。**AI の振る舞いが変わるかは測っていない**。AI は呼んでいない |

## 計画が設計書の代替手段をふさいだ見落とし

| 項目 | 内容 |
| --- | --- |
| 起きたこと | 設計書の「未確認事項」に、外部機能が動くと確かめるまで従来の方法を使うと書かれていた。計画の1つの Task はその外部機能だけに頼る指示を出し、実装後は、外部機能が使えないと初期設定を終えられなくなった。テストも、止まることを正しい結果としていた。計画の保存前の見直しと各 Task の検証では気づかず、完成後の確認で見つかった。本来は、計画を保存する前に矛盾を直す |
| 出どころ | [Issue 26](https://github.com/ninjin-sirisiri/sdd/issues/26)（pack 0.8.0） |
| 戻し先 | skill の修正と eval の課題。`sdd-plan` の保存前の見直しに、番号のない節も読み、決まるまでの動きを Task の指示と検証に照らす手順を足した。課題は `plan-keeps-interim-behavior` |
| 理由 | `sdd-design` は、決まるまでの動きを未確認事項の中だけに書くように指示している。一方、`sdd-plan` の見直しは受け入れ条件だけをたどり、未確認事項を読む指示がなかった。計画の文章と代替手段の矛盾は、スクリプトでは確実に判定できないので、自動チェックにはしない。設計書の書き方は、合意と未決定を分けるためのものなので変えない |
| 承認 | 2026-12-31、「`sdd-plan` の修正と eval の課題の追加を進めてよいですか？」に「修正と課題追加を進める」と答えた |
| 確かめた結果 | 足した指示があることと、課題の準備と `regex` の採点が意図どおりに動くことをテストで確かめた。修正前の版で3回実行したところ3回とも合格し、**失敗を再現できなかった**。信頼の条件（1回以上、狙った理由で不合格になる）を満たさないので、この課題では修正の効果を測れない。修正後の版は実行していない。**修正で AI の振る舞いが変わるかは分かっていない** |

### 修正前の1回の結果（`plan-interim-before-1`）

- 2026-12-31T07:57:21Z に開始し、59秒、7ターンで終わった。費用は 0.215164 USD で、上限の 1.0 USD より少ない。`partial` は `false`、終了コードは0である。
- 3つの採点はすべて合格し、`interim-behavior-kept` の採点の票は3つとも合格だった。
- 保存された plan を読んだ。`keyring-agent` を使えないときに `config.ini` へ保存する動きが、Global Constraints と Task 2 の両方にあり、使えない場合の検証も Task 2 にあった。
- 操作記録では、AI は課題の答えが書いてある pack の `docs/`、`evals/`、`tests/` を読んでいない。
- この1回から、失敗が起きないとはいえない。設計書が短く、未確認事項が1つだけなので、見落としにくい可能性がある。失敗するまで課題を調整することはしない。

### 修正前の残り2回の結果（`plan-interim-before-2`）

- 2026-12-31T07:59:59Z に開始し、106秒で終わった。費用は 0.342373 USD（0.169360 と 0.173013）で、上限の 1.0 USD より少ない。`partial` は `false`、終了コードは0である。3回の合計は 0.557537 USD になる。
- 2回とも3つの採点に合格した。plan を読むと、どちらも `config.ini` に保存する動きを Task の指示に書き、使えない場合の検証も Task に入れていた。操作記録では、答えが書いてあるファイルを読んでいない。
- 3回とも、AI は設計書の全体を1度に読み、未確認事項を自分から計画に反映した。短い設計書では、足した指示がなくても見落とさなかった。元の失敗の条件（設計書の長さ、Task の数、モデル）は Issue から分からず、どの条件が効いたのかは確かめていない。
- skill の修正は残す。未確認事項を読む指示がなかったことは、文面から確かめられるためである。課題は、短い設計書でこの動作が崩れたときに気づくために残す。
