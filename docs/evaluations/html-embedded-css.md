# HTML への CSS の埋め込み: 確認の記録

- 設計書: `docs/sdd/specs/2026-12-31-html-embedded-css-design.md`
- 計画: `docs/sdd/plans/2026-12-31-html-embedded-css.md`
- 規則の再生: `docs/sdd/replays/html-embedded-css.md`
- モデルを呼ぶ評価は行っていない。

## 変換の前後（AC-06、2026-12-31）

`python3 scripts/html-docs restyle --all` を実行し、前後の HTML を機械で比べた。

| 項目 | 結果 |
|---|---|
| 対象の HTML | 65件（既存の63件と、この変更の設計書と計画） |
| 変えた、変わらなかった、外した、失敗した | 65、0、0、0 |
| 指紋が同じ | 65件 |
| 自動部分を除いたバイト列の SHA-256 が同じ | 65件 |
| `<body>` から後ろの SHA-256 が同じ | 65件 |
| Markdown の SHA-256 が同じ | 65件 |
| CSS をリンクで読み込む HTML | 65件 → 0件 |
| `html-docs check --paths`（65組） | 通った。CSS についての警告はない |

HTML の形は、既定（strict）が52件、`authored-v1` が13件である。`semantic-v1` の HTML はない。

## 単独で開いた表示（AC-01、2026-12-31）

HTML を1件ずつ、ほかのファイルがないディレクトリに置き、Chromium で `file://` から開いた。

| 形 | ファイル | `font-family` の計算値 | 画像 |
|---|---|---|---|
| strict | `docs/adr/0001-land-stacked-prs-without-restack.html` | `ui-sans-serif, system-ui, sans-serif` | 明暗とも崩れなし |
| `authored-v1` | `docs/sdd/specs/2026-12-31-html-embedded-css-design.html` | 同じ | 明暗とも崩れなし |
| `semantic-v1` | `tests/fixtures/adr/0001-queue-choice.html` を変換したもの | 同じ | 明暗とも崩れなし |

`semantic-v1` は、リポジトリに実例がないため、テスト用の見本を同じコマンドで変換して使った。3件とも、背景色は明るい配色と暗い配色で切り替わり、横にはみ出さず、読み込みの失敗はなかった。

## 範囲と全テスト（AC-19、2026-12-31、変換のコミットの後）

| 確認 | 結果 |
|---|---|
| `origin/main` から変わった対象の Markdown | この変更の設計書と計画の2件だけ |
| 全テスト（4分割） | 432、712（ほかにスキップ1）、669、807 が通った。4つとも終了コード0 |
| 規則の再生 | 終了コード0 |
| `python3 scripts/plugin-version --base origin/main` | 0.12.0 で通った |
| `python3 scripts/html-docs check --base origin/main` | 通った |

その後、実装に関わっていない AI の確認で、自動部分の一部の行だけを消すと元に戻らない場合が見つかり、直した（AC-15）。直した後のコード（`97eb699`）で全テストと再生をもう一度実行し、2,624件が通った（ほかにスキップ1、終了コードはすべて0）。

変換だけのコミットは、導入済みの 0.11.0 の hook が拒否した。人の許可を得て、そのコミットの間だけ HTML の自動作成を無効にし、直後に元の設定へ戻した。

## Claude Desktop での表示（AC-02、2026-12-31）

- 開いたファイル: `docs/sdd/specs/2026-12-31-html-embedded-css-design.html`（1ファイルだけを渡した）
- 人の答え: 「CSS付きで表示された」
- 結果: 合格
