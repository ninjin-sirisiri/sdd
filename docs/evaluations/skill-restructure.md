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

最終の Markdown と食い違う digest の HTML で不合格になる採点は、資料の範囲では見つからなかった。形の採点は一致の確認ではない。人の判断は次の「人に相談した結果」に記録した。

### モデルを呼ばない読み込みの確認

- 実行した人: 人。自分の Terminal で行った。この Task の実行者は、worktree の隔離の確認が `eval` という語を含むコマンドを拒否したため、実行していない。
- 対象: commit `55d4c33` の worktree から `rsync -a --exclude .git --exclude .sdd --exclude .claude ./ "$WORK/pack/"` で作った pack の複製。
- コマンド: `claude plugin eval "$WORK/pack" --case '__no_such_case__' --max-cost-usd 0.01 --no-publish --trust-plugin --json "$WORK/out.json"`
- 出力: `No eval cases found matching --case "__no_such_case__" under <WORK>/pack.`、続けて `Wrote <WORK>/out.json`。終了コードは 1（`exit=1`）で、課題が1つも一致しなかったときの想定どおりの値。
- `out.json`: `schemaVersion` 1、`claudeVersion` 2.1.331、`startedAt` 2026-12-02T07:29:07.611Z、`durationSeconds` 0、`costUsd` 0、`partial` false、`suite.caseFilter` `"__no_such_case__"`、`cases` は空、`aggregates.casesTotal` 0。エラーの項目はない。
- 範囲: pack が読み込みエラーなしで読み込まれ、課題が実行されず、費用が 0 だったことを示す。課題の絞り込みが何も選ばなかったため、spec-save-format が解析できたことまでは、この確認だけでは示さない。課題の書式の検査は `tests/test_eval_cases.py` による。

### 雛形の確認

- 実行した人: 人。自分の Terminal で、空の使い捨てディレクトリ（plugin のルートではない）から行った。
- コマンド: `claude plugin eval init --bare probe-suite --eval-dir evals`。出力は `Created evals/probe-suite/prompt.md and evals/probe-suite/graders/criteria.md`、終了コード 0。
- 先に2回失敗している。`--eval-dir` なしは「not a plugin or skill folder」、絶対パスの `--eval-dir` は「--eval-dir must be a relative path inside the plugin」で、どちらもファイルはできなかった。
- `prompt.md` の雛形: frontmatter は `max_turns: 10` と `allowed_tools: [Read, Glob, Grep, Skill]`、本文は「TODO: describe what the agent should do」。
- `graders/criteria.md` の雛形: frontmatter は `type: llm` と `weight: 1`、本文は「TODO: describe what a successful response looks like」。
- 結論: 雛形が出す採点は `llm` の基準だけである。HTML の digest と最終の Markdown を比べられる採点は増えず、資料の読みと一致する。人の「形の確認で受け入れる」という判断は変わらない。

### 確認できていないこと

- `match: "contains"` は資料に載っていない。資料にあるのは既定（見つかれば合格）と `not_contains`、`count:N` である。`case.yaml` では `match` を省いて既定の「含む」にしている。

### 人に相談した結果

2026-12-02 に人が「形の確認で受け入れる」と答えた。HTML の digest は、`html-digest-meta`（meta の形の `regex`）と `html-docs-check-run`（`html-docs check` を実行したかを見る `tool_used`）だけで採点する。資料の採点の種類に、最終の Markdown と食い違う digest で不合格になるものがないためである。

これは AC-07 の「digest が Markdown と一致する」を採点する要件を、人の判断で弱めたものである。spec-save-format は、HTML の digest と最終の Markdown の食い違いを検出できない。`html-digest-meta` は digest の形、`html-docs-check-run` はコマンドの実行の有無を見るだけで、どちらも一致の確認ではない。
