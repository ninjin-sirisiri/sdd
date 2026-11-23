# Plan Check Enforcement Implementation Plan

**Goal:** 担当 Task の検証が欠けた plan を有効化済みの OpenCode で保存前に拒否し、同じ検査を Git のステージ済み内容にも実行できるようにする。

**Architecture:** 共通 validator が plan と参照先の spec を照合し、OpenCode の候補内容と Git index の両方に同じ判定を適用する。選択と旧 spec の登録はローカルのリポジトリで共有し、hook の準備と動作確認は checkout ごとに行う。

**Tech Stack:** Python 3.11+、pytest、Git、TypeScript、OpenCode V2、Markdown スキル。

**Spec:** `docs/sdd/specs/2026-11-23-plan-check-enforcement-design.md`

## Global Constraints

- 検査するのは文書の構造と条件 ID の対応関係。検証が実際に仕様違反を検出できるかは、従来どおり `sdd-plan` が判断する。ID の一致をもって検証の妥当性、spec の承認、Task の完了を証明したことにはしない。
- 旧文書の一括検査・移行、他ホストの保存前拒否、Git hook の自動導入、グローバル設定の編集、有効化に伴う自動コミット・push は行わない。設計履歴、HTML の同期、Task 抽出、実行台帳、承認済み文書の改訂規則は変えない。
- シェル、外部エディタ、対象外の OpenCode ツールによる書き込みを止める仕組みではない。
- 変更のない plan や削除だけの操作を検査対象にせず、spec 単体の保存も止めない。
- 設定をコミット対象にせず、ローカルの読み込み設定を作るときは既存のファイルを上書きしない。
- 実サービスや実データは不要。

## File Structure

- `scripts/sdd-plan-check`、`scripts/sddlib/plan_check.py`、`tests/test_plan_check.py`：構造の照合、旧形式の判定、ステージ検査。
- `adapters/opencode/`：V2 hook、ネイティブツール入力からの候補内容の確定、セッション内の状態確認とテスト。
- `scripts/sddlib/`、`tests/`：リポジトリ共通の選択・旧 spec 登録、worktree ごとの読み込み準備、隔離したテスト。
- `skills/sdd-design/SKILL.md`、`skills/sdd-plan/SKILL.md`、`skills/sdd/SKILL.md`、`skills/using-git-worktrees/SKILL.md`、`README.md`：選択、準備、保存前の停止条件と復旧方法。
- `docs/evaluations/plan-check-enforcement.md`：実機の手順と結果。生ログや一時設定は使い捨てリポジトリまたは Git 管理外の場所に置く。

## Task 1: Validate acceptance coverage and staged documents

**Spec and dependencies:** `docs/sdd/specs/2026-11-23-plan-check-enforcement-design.md` の「共通 validator と旧 spec」と「OpenCode と Git の検査経路」の共通判定・Git 側。条件と Task の書式は `docs/sdd/specs/2026-11-22-design-intent-and-plan-handoff-design.md` の「共有契約：条件 ID と Task 内の検証」が正本。先行 Task なし。

**Deliverable:** `scripts/sddlib/plan_check.py` に候補 plan と参照 spec の内容を照合する共通処理を実装する。`scripts/sddlib/md.py` の Task とコードフェンスの境界に揃え、`task-brief` の形式は変えない。呼び出し側が内容の取得元を指定できるようにし、ステージ検査は plan と参照先を必ず index から読む。旧 spec の登録情報は入力として受け取り、完全一致の場合だけ例外にする。実際の登録を保存・読み込みする処理は Task 3 でつなぐ。`python3 <pack-root>/scripts/sdd-plan-check --staged` からパスと診断が得られ、合格・対象外は `0`、文書の不備は `1`、実行エラーは `2` を返す。

### Verification

- `AC-01`: `tests/test_plan_check.py` で有効な文書と、宣言・条件見出し・検証の欠落、重複・未知 ID、重複 Task 番号・検証ブロック、コード・Task 外にだけ置いた参照、不明または範囲外の spec パスを一つずつ比較する。同じ ID を別々の Task が検証する有効例を通す。違反例を通す、または位置や ID を特定できない診断は失敗。テスト結果と代表診断を残す。
- `AC-02`: 明示登録とパス・内容が一致する旧 spec は対象外と表示し、同じファイルでも未登録、内容だけ変更、パスだけ変更、未知または壊れた宣言の場合は拒否する。旧文書のハッシュが変わらないことと、例外・拒否を区別した診断を記録する。
- `AC-04`: 使い捨て Git リポジトリで、不備のある plan をステージしてから作業ツリーだけ修正し、終了コード `1` が続くことを確認する。別ケースでは新規 plan をステージしたまま、参照先の spec をステージ済み版と作業ツリー版で食い違わせ、結果が index の内容だけに従うことを確認する。修正版のステージは `0`、入力取得が失敗する場合は `2`。移動先は検査し、変更なし・削除だけは対象外とする。同じ文書組を共通処理へ渡した場合との診断比較を残す。

## Task 2: Reject invalid native OpenCode writes before mutation

**Spec and dependencies:** `docs/sdd/specs/2026-11-23-plan-check-enforcement-design.md` の「OpenCode と Git の検査経路」「リポジトリ単位の有効化」の状態確認、「変更対象と実機検証」。Task 1 の共通判定を使用し、リポジトリ共通設定との接続は Task 3 が担当する。

**Deliverable:** `adapters/opencode/` に V2 の `execute.before` から `write` / `patch` を検査するアダプタを作る。`html_docs_v2_plugin.ts` で使っている V2 登録の既存例を参照するが、HTML のポリシーとは分ける。`patch` の適用後の内容を変更前に確定し、移動先と複数 plan を含む呼び出しは全件合格するまで実行させない。参照 spec の同時変更や候補を確定できない入力、validator の起動失敗は明示して止める。現在のセッションと checkout で hook と validator を経由する、書き込みのない状態確認も提供する。Task 3 のセットアップが未実装の段階では、使い捨て checkout だけにアダプタを登録して検証する。

### Verification

- `AC-03`: 使い捨て checkout に本物のアダプタを読み込ませ、実際の OpenCode V2 の `write` と `patch` で、試用の「初回から Parallel のみ。本番の模擬フォールバックなし」のうち後者に対応する行だけを欠いた案を送る。拒否理由に欠けた ID があり、新規パスは作られず、更新・移動前の内容とパスは変わらないことを確認する。有効な変更も混ぜた複数ファイルの `patch` では一部も書かれないことを確かめ、修正した案では両ツールの成功と実ファイルの内容を確認する。別の回帰テストでは spec 同時変更・候補確定失敗・validator 起動失敗が書き込み前に止まり、対象外の書き込みは通ることを確認する。バージョン、ツール引数・結果、パスとハッシュを保存する。モデルがツールを呼ばない、権限が先に拒否する、単体テストだけの場合は実機確認の合格にしない。
- `AC-06`: 状態確認が現在の hook と validator の正常応答を得た場合だけ成功することを試す。設定ファイルの存在だけ、別セッションの結果、validator 起動失敗を成功にしたら失敗。状態確認前後で plan の内容や存在が変わらないことと、失敗時の診断を残す。

## Task 3: Share activation and legacy registrations across worktrees

**Spec and dependencies:** `docs/sdd/specs/2026-11-23-plan-check-enforcement-design.md` の「共通 validator と旧 spec」の登録、「リポジトリ単位の有効化」。Task 1 の validator・CLI と Task 2 の OpenCode アダプタを接続する。

**Deliverable:** Git の共通ディレクトリで識別したローカル状態から、有効・無効と明示確認済みの旧 spec のパス・ハッシュを読み込めるようにする。hook は書き込みのたびに選択を読み、Git CLI はその選択に関係なく同じ旧 spec 登録を参照できるようにする。現在の checkout と既存 linked worktree を一度の選択で準備し、後から作られた worktree には既存の選択を変えずに準備できる処理を用意する。無関係な設定や既存ファイルを上書きせず、同じ準備を重ねても壊れないようにする。

### Verification

- `AC-02`: 人の明示確認を表す登録操作の前後で、同じ旧 spec が OpenCode と `--staged` の両方で拒否から対象外に変わることを確認する。変更した内容では再び拒否され、別 clone に登録が漏れないことと、旧文書が編集されないことを結果とハッシュで示す。
- `AC-04`: 既存の `core.hooksPath` と pre-commit がある試用先で有効・無効を切り替える。設定値と hook のハッシュ、Git の追跡差分が変わらず、明示実行した `--staged` は無効化の前後で不備を検出することを記録する。
- `AC-05`: 同じリポジトリの既存・後から追加した別ディレクトリの linked worktree、別 clone、無関係なリポジトリを比較する。有効化は同じリポジトリだけに伝わり、初回準備を繰り返しても重複しない。hook がロード済みの linked worktree でも無効化後の次の対象書き込みがこの hook に止められないことを確認する。既存の読み込みファイルと衝突するケースでは上書きせず未確認になることを内容比較と診断で示す。

## Task 4: Wire the SDD workflow and verify the complete path

**Spec and dependencies:** `docs/sdd/specs/2026-11-23-plan-check-enforcement-design.md` の「リポジトリ単位の有効化」「変更対象と実機検証」。Tasks 1–3 の実装が必要。`docs/sdd/specs/2026-11-22-design-intent-and-plan-handoff-design.md` の「plan の保存判定と実行への引き継ぎ」は維持する。

**Deliverable:** `sdd-design` の開始時だけ選択を変更できるようにし、既存 worktree の準備や再読み込みを案内する。後から SDD が作る worktree の作成経路と、Git で直接作った worktree で最初に SDD を開始する経路から、選択を変えずに自動準備する。`sdd-plan` は意味上の検証レビューを残し、対象 plan の保存直前に状態を確認する。待ち状態なら Markdown も HTML も書かず、有効なら `write` または `patch` を使い、拒否を他の経路で回避しない。`README.md` に設定範囲と使い方・復旧方法を載せ、実機の結果を `docs/evaluations/plan-check-enforcement.md` にまとめる。

### Verification

- `AC-01`: 全 ID を書いたが模擬成功しか観測しない plan 案を、共通 validator と `sdd-plan` に別々に通す。構造検査は合格しても、スキルは本番経路と失敗時の非フォールバックを別々に検証する形に直すまで保存しないことを確かめる。両者の結果と実ファイルの有無を記録する。
- `AC-03`: 手動でプラグイン登録を追加せず、使い捨てリポジトリの `sdd-design` から有効化する。メイン checkout で `write` と `patch` の失敗・成功を再確認し、別 worktree でも選択をやり直さずに欠落案が拒否されること、未有効の別リポジトリではこの hook が拒否しないことを実機で確かめる。Task 2 と同じく実ツール結果とパス・ハッシュを記録する。
- `AC-05`: 開始時の有効指定、指定なし、明示的な無効指定、面談途中の変更要求を、それぞれ試す。指定なしでは状態提示と質問が面談より先、途中の要求では選択が変わらず、開始時の無効化だけが全 worktree に反映されることを確かめる。SDD が作る worktree と Git で直接作る worktree の両方を試し、それぞれ作成時・初回 SDD 開始時に準備された証拠を残す。未選択の別リポジトリには設定を作らない。
- `AC-06`: 設定を作っても現在のセッションで hook が応答しない状態から開始する。状態表示は「有効化待ち」、面談と spec 作成は進められるが対象 plan の両ファイルは作られないことを確認する。同じ選択のまま復旧し、状態確認の成功後にだけ plan が保存されることを確認する。登録済みの旧 spec は条件 ID 検査の対象外と案内し、従来の手順で扱う。応答、操作順、ファイルの有無を記録する。

最終状態で `uv run --no-project --with pytest python -m pytest -q` と追加した OpenCode アダプタのテストを実行する。自動テスト、実機の書き込み結果、スキルの試用を分けて報告し、未実施の確認を合格に数えない。
