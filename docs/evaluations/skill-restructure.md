# skill の再構成の評価

[skill の再構成の設計](../sdd/specs/2026-12-02-skill-restructure-design.md)の確認結果を記録する。ほかの節は、後続の Task が追記する。

## spec-save-format の採点

### 調べたこと

2026-12-02 に Claude Code `2.1.331` の[資料](https://code.claude.com/docs/en/plugin-evals)を読み、HTML の `sdd-source-digest` が最終の Markdown と一致することを採点できる方法を探した。

- 採点の種類は `regex`、`tool_used`、`tool_order`、`file_exists`、`llm`、`baseline` の6つである。資料は「There are no custom-code graders」と明記している。
- `regex` の `target` は `last_message`、`trace`、`files`、`{ source: file, path: <path> }`、`mock_calls` である。1つの採点が見るのは1つの対象で、2つのファイルを突き合わせる指定も、ファイルのハッシュを計算する指定もない。
- `file_exists` は、作成されたファイルがパスに一致するかだけを見る。
- `llm` の判定はモデルが行う。SHA-256 を計算できないため、digest の一致の根拠にならない。

### 候補と判断

| 候補 | 判断 |
| --- | --- |
| `regex` で HTML の meta の形を見る | digest の形だけを見る。Markdown と食い違う digest でも合格する。採点には入れるが、一致の確認にはしない |
| `regex` の `target: trace` で、`html-docs check` の出力に含まれる digest と HTML の meta を後方参照で突き合わせる | `check` の実行より後に Markdown を直した場合や、`check` を実行しないまま書いた場合を区別できず、出力の形にも依存する。最終の Markdown との一致を保証しない |
| `tool_used` で `html-docs check` の実行を見る | 実行の有無だけを見る。終了コードを見られない。採点に入れてあるが、一致の確認にはしない |
| `llm` で digest の一致を判定させる | モデルはハッシュを計算できない |
| 採点を足さず、準備スクリプトや後処理でハッシュを比べる | `scaffold_script` は実行の前にしか動かない。資料に後処理の指定はなく、custom-code graders もない |

最終の Markdown と食い違う digest の HTML で不合格になる採点は、資料の範囲では見つからなかった。digest の形だけを見る採点で代えて完了にはしない。

### 確認できていないこと

- `claude plugin eval init --bare <名前>` の雛形は確認していない。この実行環境では、シェルが `claude plugin eval` を含む呼び出しを拒否した。回避は試みていない。
- コピーした pack で `--case '__no_such_case__'` を付けた読み込みの確認は、同じ理由で実行していない。
- `match: "contains"` は資料に載っていない。資料にあるのは既定（見つかれば合格）と `not_contains`、`count:N` である。`case.yaml` では `match` を省いて既定の「含む」にしている。

### 人に相談した結果

未記録。実行する側が人に相談し、その答えを `[CONTEXT]` で渡す。答えが届いたら、この節に記録して AC-07 の確認を続ける。
