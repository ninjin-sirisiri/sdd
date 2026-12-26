# 圧縮の後の再開の記録

[会話の圧縮後もメインで実装を続ける設計](../sdd/specs/2026-12-26-main-session-after-compaction-design.md)に沿った試験を記録する。手順と記録の項目は [eval の手順](eval-foundation.md#圧縮の後の再開を試す)にある。時刻はすべて UTC、費用は定価での見積もりである。元の記録は `.sdd/evals/<名前>/` にあり、Git に入らない。

## モデルを呼ばない確認

2026-12-26 に、`--force-compaction` で圧縮を起こせることを、本物の API を呼ばずに確かめた。費用はない。

- 決まった応答を返す手元のサーバーを API の代わりにした。外部と通信できない network namespace（`unshare -n`）の中で、偽の API キーだけを渡し、`env -i` で環境を空にして `sdd-eval run` を動かした。サーバーと起動用のスクリプトは一時的なもので、リポジトリに入れていない。
- 応答は、道具の呼び出しが4回と、最後の返答が1回である。1回目は Task 1 の `task-brief` の呼び出しで、入力のトークン数は2万とした。2回目を7万、その後を2.2〜2.4万とした。要約の要求には短い要約を返した。
- 2回とも revision `225d7562ba24802e5009e6d4cc0b206c704e9092`、Claude Code 2.1.358、`TMPDIR=/srv/sdd-eval-tmp`、`--runs 1` である。違いは `--force-compaction 60` の有無だけである。

| 名前 | 指定 | サーバーが受けた要求 | うち要約の要求 | 操作記録の `compact_boundary` | `compactionTrial.compactions` |
| --- | --- | --- | --- | --- | --- |
| `dry-forced` | 60 | 6 | 1 | 1（`trigger` は `auto`、`pre_tokens` は 70051） | Task 1 の途中に1回 |
| `dry-plain` | なし | 5 | 0 | 0 | 項目なし |

- 圧縮は、指定がある場合だけ、7万トークンの応答の直後に起きた。環境変数は、評価の中の Claude Code に届いている。
- namespace の中から `https://api.anthropic.com` と `http://1.1.1.1` に接続すると、どちらも `Couldn't connect to server` で失敗した。要求はすべて手元のサーバーが受けた。
- 応答は何も実装しないので、どちらの回も採点は不合格である。確かめたのは、圧縮が起きるかどうかだけである。
- **費用の見張りは、要約の要求の費用を見積もりに入れない。** `dry-forced` の見積もりは 0.637 USD、`total_cost_usd` は 0.917 USD だった。`dry-plain` ではどちらも 0.637 USD だった。本番では、この分の余裕を見る。
- API の宛先を変えているので、本物の API でも同じ割合で圧縮が始まるとは言えない。
