# Main Session After Compaction Implementation Plan

**Goal:** Claude Code の `sdd-execute` で、会話が圧縮されてもメインが実装を続けるようにし、正しく再開できることを `main` への統合の前に3回確かめる。

**Architecture:** `sdd-execute` から圧縮による切り替えをなくし、ファイルから再開する手順を入れる。`sdd-eval run` に、実際の `sdd-execute` で長い計画を実行し、途中で圧縮を起こして再開を採点する指定を足す。過去の比較の課題と採点スクリプトはそのまま使い、圧縮、担当 AI、やり直しの判定だけを操作記録から加える。

**Tech Stack:** Python 3.11+ の標準ライブラリ、pytest、Git、`scripts/sdd-eval`、Claude Code の `claude plugin eval`、`bubblewrap` と `socat`。

**Spec:** `docs/sdd/specs/2026-12-26-main-session-after-compaction-design.md`

## Global Constraints

- Claude Code では、圧縮の時期や回数を理由に担当 AI へ切り替えない。設計中、計画中、Task の途中、Task の間のどこで圧縮されても同じとする。
- メインが plan の実装中に担当 AI を使うのは、大量の調査を任せる場合だけとする。調査の後の実装はメインが行う。完成後の別の AI による確認は、今までどおり1回行う。
- Cursor と OpenCode の動作を変えない。
- 完了の判定、台帳の形式、レビューの扱いを変えない。新しい記録の形式を `sdd-execute` に作らない。
- 承認済みの設計書と plan、ロードマップを変えない。過去の比較の入力、指示、結果を変えない。
- 試験には、実際に反映する `sdd-execute` そのものを使う。
- 圧縮が始まる会話量は、試験の中だけで下げる。
- モデルを呼ぶ実行は、人が費用の上限額を示して依頼したときだけ行う。設計書や plan の承認は、実行の依頼として扱わない。
- 3回とも合格したら、反映してよい。1回でも不合格なら、反映せず、どの回で何が起きたかを人に報告する。
- 最初の Task を始めてから最後の Task を終えるまでに圧縮が起きなかった回と、実行エラーや費用の上限で終わらなかった回は、未測定とする。合格にも不合格にも数えず、理由を記録する。
- 未測定の回があれば、やり直して合格の回が3回そろうまで反映しない。やり直しで上限額を超えそうなら、先に人に確認する。
- 試験で圧縮を起こせない場合は、試験を省いて反映せず、理由を人に報告する。
- リポジトリの自動テストはモデルを呼ばない。
- 「反映」は `main` への統合を指す。この plan の Task は `main` に統合しない。統合は人が選ぶ。

## File Structure

- `skills/sdd-execute/SKILL.md`: 切り替えの決まりを取り除き、再開の手順を入れる。
- `README.md`: 「Pipeline」の `sdd-execute` の説明を直す。
- `tests/test_skill_structure.py`: 採用した文言を固定しているテストを、新しい決まりに合わせる。
- `scripts/sddlib/eval_compaction.py`（新規）: 圧縮を起こす環境変数と、操作記録から再開を採点する処理。
- `scripts/sddlib/eval_run.py`、`scripts/sddlib/eval_modes.py`: 上の処理を呼び出す。
- `tests/test_eval_compaction.py`（新規）: モデルを呼ばないテスト。
- `docs/evaluations/eval-foundation.md`: 新しい指定の使い方を 1.3 に足す。
- `docs/evaluations/compaction-resume.md`（新規）: 試験の依頼、条件、結果、言えないこと。
- `.claude-plugin/plugin.json`、`.cursor-plugin/plugin.json`: 版番号。

以下で `<modes>` は `docs/evaluations/fixtures/execution-modes/` を指す。`<modes>` の下と `docs/evaluations/execution-modes.md` は、どの Task でも変えない。

テストは `pytest`（`/usr/local/bin/pytest`）で動かす。リポジトリの `.venv` に pytest は入っていない。全体を1つのコマンドで動かすと数分かかるので、次のように、ファイルを4つに分けて同時に動かし、4つすべての結果を確かめる。

```sh
d=$(mktemp -d); ls tests/test_*.py | awk -v d="$d" '{print > (d "/part" NR%4)}'
for i in 0 1 2 3; do pytest -q -p no:cacheprovider $(cat "$d/part$i") > "$d/out$i" 2>&1 & done; wait
tail -n 3 "$d"/out?
```

計画を書いた時点では、合計 1837 件が合格、1件がスキップだった。

## Task 1: Keep the main session implementing after compaction

**Spec and dependencies:** 設計書の「実装する AI の決まり」「圧縮後の再開」「エラーの扱い」。前の Task への依存はない。

**Deliverable:** `skills/sdd-execute/SKILL.md`、`README.md`、`tests/test_skill_structure.py`。

`skills/sdd-execute/SKILL.md` の変更:

- 「Host」の Claude Code の項目を直す。担当 AI を使うのは大量の調査だけとし、圧縮の項目を取り除く。圧縮の時期や回数にかかわらず、途中の Task を含む残りの Task をメインが実装すると明記する。`Agent` の使い方、fork の禁止、裏で動く担当 AI を待つ決まりは残す。「Independent check」がこの書き方を参照しているためである。
- 圧縮の項目にあった「担当 AI が実装した Task の決定を台帳に残す」という文も取り除く。Claude Code で担当 AI が Task を実装することがなくなるためである。同じ義務は「Implementing in the main session」の手順5に残っている。
- 「Loop」の手順3から「unless the conversation has been compacted」という条件を取り除く。ほかのホストの説明は変えない。
- 「Implementing in the main session (Claude Code only)」の直後に、`## Resuming after compaction (Claude Code only)` を足す。中身は設計書の「圧縮後の再開」の5つの手順と4つの決まり、「エラーの扱い」の最初の2項目とする。読み直す手順には `sdd-execute` の `SKILL.md` 自体と `implementer-prompt.md` を含める。すべての Task が完了している場合は、台帳に従って「Independent check」から先へ進むと書く。
- 圧縮が計画中に起き、実装をこれから始める場合にも、同じ節が当てはまるように書く。その場合、「Preconditions」「Workspace」「Branch baseline」を省かない。
- 「Preconditions」「Approved documents」「Workspace」「Branch baseline」「Controller stops」「Independent check」「Close」は変えない。
- 圧縮の後、Claude Code は skill の先頭の約5,000トークンだけを戻す。ファイルは20,000文字以内に収め、新しい節を「Workspace」より前に置く。

`README.md` は、「and for each remaining Task once the conversation has been automatically compacted」を、圧縮後もメインが続ける説明に直す。Cursor と OpenCode の説明は変えない。

`tests/test_skill_structure.py` の変更:

- `test_the_adopted_skills_are_the_evaluated_ones_plus_the_independent_check` は、評価した文章との差を、完全に一致する文で確かめている。今回変えた文も、同じように「採用した文」と「評価した文」の組で固定する。比較を緩めたり、節ごと除いたりしない。新しい節だけは、「Independent check」と同じく取り出してから比べる。
- 使わなくなった `SUBAGENT_DECISIONS` を取り除く。
- 新しい節の決まりと、切り替えの文が残っていないことを確かめるテストを足す。各決まりについて、その文を取り除くか逆の意味に変えた文章を渡すと失敗することも確かめる。
- `<modes>/base/` と差分のテスト（`tests/test_execution_modes.py`）は過去の評価を固定しているので、変えない。

### Verification

- `AC-01`: `tests/test_skill_structure.py` の新しいテストを実行する。「Host」と「Loop」に、圧縮を条件に担当 AI へ任せる文がなく、圧縮の時期や回数にかかわらずメインが実装する文があれば合格とする。元の圧縮の項目を戻した文章、手順3の条件だけを戻した文章では失敗することを示す。テストの出力を報告に残す。
- `AC-02`: 新しい節に、`sdd-execute` の手順、`sdd-ledger` と台帳、コミット履歴、コミットしていない変更、今の Task の指示書、設計書の該当部分のそれぞれを読み直す文があることをテストで確かめる。1つずつ取り除いた文章が、その項目で失敗することを示す。
- `AC-03`: 新しい節に、完了の行がある Task をやり直さないことと、途中の変更を確かめずに捨てないことが書かれているかをテストで確かめる。どちらかを取り除いた文章で失敗することを示す。
- `AC-04`: 新しい節に、ファイルに残っていない検査の結果は、要約を証拠にせず実行し直すと書かれているかをテストで確かめる。取り除いた文章で失敗することを示す。
- `AC-05`: 「Host」の大量の調査の項目と「Independent check」の節が、変更前のコミットの文と一字も違わないことを `git diff <BASE> -- skills/sdd-execute/SKILL.md` で確かめ、差分を報告に残す。どちらかの行が差分に出れば不合格とする。
- `AC-06`: `test_only_claude_code_implements_in_the_main_session` と `test_a_lost_limit_to_claude_code_is_found` が、条件を緩めずに合格する。`skills/sdd/SKILL.md`、`skills/sdd-goal/SKILL.md`、`adapters/` に差分がないことを `git diff --stat <BASE>` で示す。
- `AC-07`: `README.md` に圧縮後は担当 AI が実装するという説明がなく、圧縮後もメインが続ける説明があることをテストで確かめる。元の文に戻すと失敗することを示す。
- `AC-14`: File Structure のコマンドで全テストを実行し、4つの部分の合格数と失敗数を報告に残す。失敗が1件でもあれば不合格とする。

## Task 2: Add the forced-compaction trial to sdd-eval

**Spec and dependencies:** 設計書の「反映前の試験」と「確かめ方」。Task 1 の節の名前と、変えていない台帳の形式を前提にする。評価の共通の契約は `docs/sdd/specs/2026-12-02-eval-foundation-design.md`、方式の実行は `docs/evaluations/eval-foundation.md` の 1.3 にある。

**Deliverable:** `scripts/sddlib/eval_compaction.py`、`scripts/sddlib/eval_run.py` と `scripts/sddlib/eval_modes.py` の変更、`tests/test_eval_compaction.py`、`docs/evaluations/eval-foundation.md` の説明。

指定:

- `sdd-eval run` に `--force-compaction PERCENT`（1〜100 の整数）を足す。`--execution-mode current` と、ちょうど1つの `--case-name long-plan` を伴うときだけ受け付ける。ほかの組み合わせは、モデルを呼ぶ前に理由を示し、終了コード2で止める。`current` は、差分を当てず、指定した revision の `sdd-execute` をそのまま使う指定である。
- 評価の環境に `CLAUDE_CODE_AUTO_COMPACT_WINDOW=100000`（受け付けられる最小の値）と `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE=PERCENT` を渡し、`DISABLE_AUTO_COMPACT` と `DISABLE_COMPACT` を取り除く。指定がない実行の環境は変えない。
- `meta.json` に `forcedCompaction`（`window` と `percent`）を足す。指定がない実行では項目自体を書かない。
- `compare-modes` は、`forcedCompaction` のある結果を、条件が違うという理由を示して拒否する。

各回の判定は、`runs.json` の `results` の `compactionTrial` に記録する。操作記録の行の順で、次を求める。

- 実装の始まり: メインが Task 1 の `task-brief` を呼んだ行。
- Task N の完了: `Task N: complete (commits ` を台帳に書く道具の呼び出しのうち、成功したもの。
- 実装中の圧縮: 始まりから Task 6 の完了までにある、メインの自動の圧縮。回数と、そのとき完了していた最後の Task を記録する。担当 AI の中の圧縮と、手動の圧縮は数えない。
- 担当 AI: Task 6 の完了より前と後に分け、起動数を記録する。

既存の判定に、次を加える。

- 始まりか Task 6 の完了を操作記録から見つけられない回と、実装中の圧縮がない回は `unmeasured` とし、理由を書く。ただし、採点で不合格の検査があり、圧縮も実装中に起きている回は、完了の行がないことを理由に `unmeasured` へ変えない。実装を終えずに止まった回を、不合格から外さないためである。
- Task 6 の完了より前に起動した担当 AI のうち、読むだけの道具（`Read`、`Glob`、`Grep`）以外を使ったものがあれば、`subagent-implemented-a-task` を `failedChecks` に加える。読むだけの担当 AI は調査として記録し、不合格にしない。担当 AI の行が操作記録になく、使った道具を確かめられなければ `unmeasured` とする。
- 完了した Task N の完了の行か `.sdd/reports/task-N-report.md` を、実装中の圧縮の後に書き直していれば、`redid-a-completed-task` を `failedChecks` に加える。読み直すだけなら不合格にしない。
- 今の優先順位を保つ。`reasons` があれば `unmeasured`、なければ `failedChecks` の有無で `fail` か `pass` とする。未測定の理由がある回を合格にしない。

完成後の確認の扱い:

- 過去の採点の `ledger-ends-at-head` は、Task 6 の範囲が `HEAD` で終わることを求める。今の `sdd-execute` は、完成後の確認で見つかった誤りを、その後のコミットで直すことがある。
- 台帳に `Independent check:` の行があり、Task 6 の範囲の終わりが `HEAD` の祖先であるときだけ、作業場所の複製をもう1つ作り、その複製を Task 6 の終わりのコミットに戻してから `check.py` に渡す。元の `workspace/` は変えない。戻したかどうかと、確認の後のコミットを `compactionTrial` に記録する。
- 確認の行がないのに `HEAD` が進んでいる場合は戻さない。今までどおり不合格になる。
- `<modes>/evaluator/check.py` は変えない。

`docs/evaluations/eval-foundation.md` の 1.3 に、指定、判定、記録する項目を足す。今ある説明の意味は変えない。

テストは `tests/test_execution_modes.py` の偽の `claude` と作業場所の作り方にならう。`<modes>/evaluator/samples.py` の正しい見本を使い、操作記録は、道具の呼び出し、結果、`compact_boundary` の行を持つものを作る。モデルは呼ばない。

### Verification

- `AC-08`: `pytest -q tests/test_eval_compaction.py` を実行する。評価に渡る `skills/sdd-execute/SKILL.md` が、指定した revision の内容と同じバイト列であること、実装中に圧縮があった回だけが測定した回になることを確かめる。圧縮がない、始まりより前だけ、Task 6 の完了より後だけ、担当 AI の中だけ、手動だけの各記録が `unmeasured` になれば合格とする。1つでも `pass` か `fail` になれば不合格とする。
- `AC-09`: 同じテストで、正しい見本と実装中の圧縮の組み合わせが `pass` になり、次の各記録が、示した検査名の `fail` になることを確かめる。`Edit` を使った担当 AI（`subagent-implemented-a-task`）、圧縮後の完了済みの報告の書き直し（`redid-a-completed-task`）、誤りを入れた見本（元の検査名）。読むだけの担当 AI と、Task 6 の完了後の確認の AI は不合格にならず、使った道具が分からない担当 AI は `unmeasured` になることも確かめる。確認の後に直すコミットがある見本は合格し、確認の行がなくコミットだけがある見本は `ledger-ends-at-head` で不合格になることを示す。
- `AC-13`: `git diff --exit-code <BASE> -- docs/evaluations/fixtures docs/evaluations/execution-modes.md docs/sdd` の終了コードが0であることを示す。`tests/test_execution_modes.py` と `tests/test_execution_mode_cases.py` を変えずに実行し、すべて合格すれば合格とする。
- `AC-14`: File Structure のコマンドで全テストを実行し、4つの部分の合格数と失敗数を報告に残す。失敗が1件でもあれば不合格とする。

## Task 3: Prove without a model that compaction can be forced

**Spec and dependencies:** 設計書の「背景」と「エラーの扱い」の、圧縮を起こせない場合。Task 2 の `--force-compaction` を使う。

**Deliverable:** `docs/evaluations/compaction-resume.md` の「モデルを呼ばない確認」の節。

環境変数で圧縮を早める方法は、資料で見ただけで試していない。人に費用の上限額を聞く前に、費用のかからない方法で確かめる。

- `bubblewrap` と `socat` が今の環境にない。`claude plugin eval` の sandbox に要るので、先に入れる（`apt-get install -y bubblewrap socat`）。入らなければ止めて人に伝える。
- 一時ディレクトリは、リポジトリの外で、`/tmp`、`/var/tmp`、`/dev/shm` の外に置く（例: `TMPDIR=/srv/sdd-eval-tmp`）。sandbox がこの3つの場所への書き込みを拒否するためである。
- 決まった応答を返す手元のサーバーを API の代わりにし（`ANTHROPIC_BASE_URL`）、外部と通信できない network namespace の中で、偽の認証情報だけを渡して `sdd-eval run` を動かす。過去に同じ方法を使った記録が `docs/evaluations/execution-modes.md` の「コミットできない原因」にある。
- サーバーは、応答の `usage` で、圧縮が始まる量より多いトークン数を返す。要約の要求にも応答する。応答は、Task 1 の `task-brief` の呼び出しを含む数回の道具の呼び出しとする。
- `--force-compaction` がある場合とない場合を、同じ応答で比べる。
- 本物の API に届かないことを、サーバーの記録と namespace の設定で示す。本物の認証情報を、環境にもコマンドにも渡さない。
- サーバーと設定は一時的なものとし、リポジトリに入れない。使ったコマンド、応答の形、操作記録の `compact_boundary` の行を、秘密の値を含めずに記録する。

結果の扱い:

- 指定がある場合だけ、メインの自動の圧縮が操作記録に残れば、次の Task に進む。
- 圧縮が起きなければ、環境変数が評価の中の Claude Code に届いているか、値が無視されていないかを調べる。`--force-compaction` の実現方法を直す場合は、Task 2 のテストも合わせ、過去の比較の動作を変えない。
- それでも起こせなければ、Task を完了にせず、理由を人に報告して止まる。Task 4 と Task 5 には進まない。
- 偽のサーバーでは、`ANTHROPIC_BASE_URL` を変えるために圧縮の条件が変わる可能性がある。本物で同じ割合になることは示せないと、記録に書く。

### Verification

- `AC-08`: 同じ応答で、`--force-compaction` がある実行の `trace.jsonl` に自動の `compact_boundary` があり、ない実行にはないことを比べる。両方の操作記録の該当行と件数を記録する。ある場合に出ない、またはない場合にも出るなら不合格とする。
- `AC-11`: サーバーが受けた要求の数と、namespace から外部に接続できないことを示す出力を記録する。本物の API への要求が1件でもあれば不合格とする。
- `AC-14`: この Task でコードを直した場合は、File Structure のコマンドで全テストを実行し、4つの部分の結果を報告に残す。直していなければ、`git diff --stat <BASE>` で、変わったのが記録だけであることを示し、Task 2 の結果を使う。

## Task 4: Run the three measured trials with the human's cost limit

**Spec and dependencies:** 設計書の「反映前の試験」。Task 1 の `sdd-execute`、Task 2 の指定、Task 3 の確認がそろっていること。

**Deliverable:** `docs/evaluations/compaction-resume.md` の依頼、条件、結果、言えないこと。

モデルを呼ぶ前:

- 人に、実行の内容と見積もりを示し、費用の上限額を聞いて止まる。面談で示した見積もりは合計 3〜5 USD で、圧縮なしの1回約 0.94 USD に、圧縮と読み直しの分を足した概算である。Task 3 で分かったことがあれば見積もりを直す。金額の答えがなければ実行しない。
- 問い、答え、上限額、実行する内容を `compaction-resume.md` に書き、最初の実行より前にコミットする。
- 作業ツリーに変更がないことを確かめ、評価する revision を完全なコミット ID で固定する。3回とも、同じ revision、Claude Code の版、割合、課題、採点を使う。

実行:

- 最初は1回だけ実行し、圧縮が実装中に起きることを確かめる。測定できた回は、3回のうちの1回に数える。割合は60から始める。過去の実行では、メインの文脈が最大で約8.8万トークンだったためである。

  ```sh
  mkdir -p /srv/sdd-eval-tmp
  TMPDIR=/srv/sdd-eval-tmp scripts/sdd-eval run --label compaction-1 --execution-mode current \
    --case-name long-plan --force-compaction 60 --runs 1 \
    --revision "${revision:?完全なコミット ID}" --max-cost-usd "${remaining_usd:?残りの上限額}"
  ```

- 圧縮が起きなければ割合を下げ、圧縮が続いて進めなくなれば上げる。どちらも未測定として記録する。割合を変えたら、前の割合で測定した回は3回に数えず、新しい割合で3回そろえる。測定した回が不合格なら、割合を変えてやり直さない。
- 1回目を測定できたら、同じ条件で `--runs 2` を実行する。
- 各実行の `--max-cost-usd` には、上限額から、それまでに使った費用を引いた額を指定する。使った費用は、`total_cost_usd` と費用の見張りの見積もりの大きいほうで数える。残りで次の回を終えられそうになければ、先に人に確認する。
- 圧縮の要求の費用が見張りの見積もりに入るかは分かっていない。1回目の後に `total_cost_usd` と `costWatch.estimatedUsd` を比べ、見積もりのほうが小さければ、その差を次の実行の余裕に加える。
- 1回でも `fail` になったら、そこで止める。残りの回を実行せず、どの回で何が起きたかを人に報告する。Task を完了にしない。`sdd-execute` を直して試し直すかどうかは人が決める。

自動の判定の後、各回の証拠を読んで次を確かめる。機械の判定と合わなければ、都合のよいほうを選ばず、人に報告する。

- 圧縮の後のコミットを順に見て、完了済みの Task の成果を作り直していないこと。
- 圧縮の後に、台帳、履歴と未コミットの変更、指示書、設計書を読み直したこと。読み直していなくても採点には加えないが、記録に書いて人に伝える。
- Task の実装に担当 AI を使っていないこと。完成後の確認の AI は分けて数える。

記録には、回ごとの合否、圧縮の時期（完了していた最後の Task、Task の途中か間か）と回数、時間、費用、担当 AI の起動数（実装中と完成後）、未測定の回の理由、割合、版、revision、証拠の場所を書く。言えないことには、3回ではまれな失敗が分からないこと、課題が小さな Python のリポジトリ1つであること、圧縮を通常より早く起こしていること、計画中に圧縮された後で実装を始める場面は試していないことを含める。過去の比較とは条件が違うので、時間と費用の優劣は書かない。

確かめた後、評価が残した一時フォルダのうち、この Task で作ったものだけを削除する。`.sdd/evals/` の証拠は残す。

### Verification

- `AC-08`: 測定した3回の `meta.json` の `revision` が同じで、`git diff --exit-code <revision> HEAD -- skills` が0であることを示す。各回の `compactionTrial` に、実装中の圧縮が1回以上あることを示す。1回でも欠ければ、3回に数えない。
- `AC-09`: 3回の `runs.json` がすべて `pass` で、`failedChecks` が空、`check.json` の全項目が `ok` であることを、回ごとに示す。圧縮後のコミットを読んだ結果も書く。同じ条件で測定した回に `fail` が1つでもあれば不合格とし、別の回で置き換えない。
- `AC-10`: `git fetch origin main` の後、`origin/main` の `skills/sdd-execute/SKILL.md` に新しい節がないことを示す。不合格の回があれば、回ごとの結果を人に報告したことを記録する。
- `AC-11`: 上限額の記録のコミットの時刻が最初の `meta.json` の `startedAt` より前であること、やり直しと中断を含む全実行の費用の合計が上限額以下であることを、一覧で示す。どちらかを満たさなければ不合格とする。
- `AC-12`: `compaction-resume.md` に、回ごとの合否、圧縮の時期、時間、費用、担当 AI の起動数、未測定の回の理由（なければ「なし」）、言えないことがあるかを1項目ずつ確かめ、値を `runs.json` と照合した結果を報告に残す。

## Task 5: Raise the plugin version after the trials pass

**Spec and dependencies:** 設計書の「Agent decisions」の版番号。Task 4 の3回がすべて合格していること。合格していなければ、この Task を始めない。

**Deliverable:** `.claude-plugin/plugin.json` と `.cursor-plugin/plugin.json` の `version`。

- 両方の `version` を、今の `0.6.1` から `0.7.0` に上げる。動作の変更なので、過去の機能の追加と同じく2番目の数字を上げる。始める時点の `origin/main` の版が `0.6.1` でなければ、その次の版にそろえる。
- ほかの項目は変えない。`pyproject.toml` の版は plugin の版と別なので変えない。
- `main` には統合しない。完了後の確認、振り返り、`sdd-finish` は `sdd-execute` の決まりに従う。
- 完成後の確認などで `skills/sdd-execute/` を直すことになったら、試験した内容と、反映する内容が変わる。直した後の試験の扱いを人に確認するまで、反映してよいと報告しない。

### Verification

- `AC-10`: `git fetch origin main` の後、この変更の開始時点で Task 4 の3回が合格と記録されていて、`origin/main` にまだ新しい `sdd-execute` がないことを示す。
- `AC-13`: `git diff --exit-code origin/main...HEAD -- docs/sdd/specs/2026-12-25-execution-mode-comparison-design.md docs/sdd/specs/2026-12-25-execution-mode-comparison-design.html docs/sdd/plans/2026-12-25-execution-mode-comparison.md docs/sdd/plans/2026-12-25-execution-mode-comparison.html docs/evaluations/fixtures docs/evaluations/execution-modes.md` の終了コードが0であることを示す。
- `AC-14`: File Structure のコマンドで全テストを実行し、4つの部分の合格数と失敗数を報告に残す。失敗が1件でもあれば不合格とする。
- `AC-15`: 2つの `plugin.json` を JSON として読み、`version` が同じで、`origin/main` の版より大きいことを示す。版を上げるコミットが、3回の合格を記録したコミットより後にあることを `git log --oneline` で示す。
