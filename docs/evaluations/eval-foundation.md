# Eval の手順

[eval の土台の設計](../sdd/specs/2026-12-02-eval-foundation-design.md)に沿って、同じ課題を Claude Code で実行し、pack の変更前後を比べる。

## 1. 手順

### 1.1 実行する

モデルを呼ぶ実行は、人が費用の上限額を示して依頼したときだけ行う。設計書の承認だけでは実行しない。毎回 `--max-cost-usd` に正の米ドル額を指定する。基準の実行の予算はスイート1回あたり10ドル以内、変更前後の比較の予算は合計20ドル以内とする。

[Claude Code のオプション仕様](https://code.claude.com/docs/en/plugin-evals#command-options)では、`--max-cost-usd` は各回を始める前に定価ベースの費用の見積もりを確認する。到達後は次の回を始めないが、実行中の回は続くため、最終的な費用の見積もりが指定額を超えることがある。依頼された予算に対して余裕を持たせて指定する。

Claude Code 2.1.269 以降が使える環境で、pack のルートから実行する。次は `approved_usd` に依頼を受けた実行の指定額を設定した場合の例。コマンドを確認するだけなら `--dry-run` を付ける。モデルは呼ばれず、結果も保存しない。

```sh
scripts/sdd-eval run --label baseline-eval-foundation \
  --max-cost-usd "${approved_usd:?指定額を設定してください}"
```

既定では `HEAD` の複製に、手元の `evals/` を載せて評価する。別のコミットを使うには `--revision`、コミット前の pack を試すには `--working-tree` を指定する。準備スクリプトはこの pack の `evals/` にあるものだけを使う。課題を絞るには `--case` を付ける。

評価モデルは `claude-sonnet-5-5`、AI 採点モデルは Claude Code の既定を使う。同時実行は1、1回の時間の上限は300秒。ターン数の上限は `ledger-new-plan` が15、`no-save-before-approval` が12、`assumption-not-agreement` が8、`stop-on-unapproved-change` が15。各課題を3回実行し、3回とも合格すれば課題の合格とする。

結果の `result.json`、実行条件の `meta.json`、Claude Code の出力先 `raw/` は `.sdd/evals/<名前>/` に置く。ラベルには未使用の名前を選ぶ。`run` は常に `--no-publish` を付け、公開の指定を受け付けない。結果は手元だけに保存し、claude.ai などへ公開しない。`.sdd/` や生の結果はコミットしない。`partial: true` の結果は基準に使わない。準備の失敗などで課題を実行できなかった場合は、その理由を記録する。

### 1.2 変更前後を比べる

同じ `evals/`、課題の集合、モデル、回数、Claude Code の版を使う。変更前と変更後を順に `run --revision` で実行し、結果のラベルを `<spec名>-before` と `<spec名>-after` にする。次は `before_revision` と `after_revision` に比較するコミットを、`before_usd` と `after_usd` に依頼の範囲内で各実行に指定する額を設定した場合の例。

```sh
scripts/sdd-eval run --label example-spec-before --revision "${before_revision:?変更前のコミットを設定してください}" \
  --max-cost-usd "${before_usd:?変更前の指定額を設定してください}"
scripts/sdd-eval run --label example-spec-after --revision "${after_revision:?変更後のコミットを設定してください}" \
  --max-cost-usd "${after_usd:?変更後の指定額を設定してください}"
scripts/sdd-eval compare example-spec-before example-spec-after
```

`compare` は保存済みの結果を読み、モデルを呼ばずに課題ごとの合格回数と費用、両方の revision、モデル、Claude Code の版を表示する。モデル、回数、Claude Code の版、課題の集合が違う場合や、途中で打ち切られた結果がある場合は比較できない。

変更後の合格回数が減った課題には「悪化の疑い」が付く。人が結果を見て判断し、悪化を受け入れる場合は承認と理由を記録する。各 Spec の完了の証拠として、比較結果は要約だけを `docs/evaluations/` に残す。

## 2. 課題の追加

1. 実際の失敗や欠陥を一つ選び、再現に必要な入力と期待する結果を決める。`evals/<課題名>/prompt.md` に依頼を書き、`graders/` や `case.yaml` に合否の条件を書く。作業場所に初期ファイルや Git の履歴が必要なら、同じ課題のディレクトリに準備スクリプトを置き、`case.yaml` で指定する。
2. 道具が「呼ばれない」ことを確かめる `tool_used` 採点には、`min: 0` と `max: 0` を両方指定する。`max: 0` だけでは、既定の `min: 1` により1回以上の呼び出しを求めてしまう。
3. 人から上限額を示した依頼を受けたら、`--revision` に欠陥がある版、`--case` に追加した課題名を指定する。手元の課題を古い pack の複製に載せて実行できる。次は `ledger-new-plan` を修正前の `ee43495` で試す例。`approved_usd` には、この実行の指定額を設定する。

   ```sh
   scripts/sdd-eval run --label ledger-before-fix \
     --revision ee43495 --case ledger-new-plan \
     --max-cost-usd "${approved_usd:?指定額を設定してください}"
   ```

4. `result.json` の採点ごとの結果を読み、狙った欠陥を理由に不合格になったことを確かめてから、その課題を信頼する。`ledger-new-plan` なら、Task 1 の brief を取り出せたかを見る。修正前に `sdd-ledger` がないことによる不合格だけでは、Task を飛ばす欠陥を検出できたとはいえない。成果を見る採点が合格した場合は、欠陥を検出できなかったと記録する。読み込みエラー、準備の失敗、途中打ち切りも、欠陥を検出した証拠には使わない。
