# Quint の再生

設計書は `docs/sdd/specs/2026-12-31-quint-replay-design.md`、計画は `docs/sdd/plans/2026-12-31-quint-replay.md`。

## 本物のライブラリでの確認

2026-12-31 に、偽のコマンドを使わずに確かめた。

- 環境: Linux 6.18.44、Python 3.13.18、Node.js 22.24.0、Rust 1.100.1
- 版: Quint 0.35.1、`quint-connect` 0.1.2、`@firfi/quint-connect` 4.1.0、`pytest-quint-connect` 1.12.0
- 見本: [`fixtures/quint-replay/`](fixtures/quint-replay/README.md)。席が2つの予約機能に、3つの決まりがある
- 条件: 手順を100通り、最大20手、同じ乱数の種

```bash
python3 docs/evaluations/fixtures/quint-replay/verify.py
```

言語ごとに、仕様どおりのコード、決まりを1つずつ破ったコード、元に戻したコードの順に、`quint-spec replay` で動かした。全体の結果は合格（終了コード 0）だった。

| コード | Rust | JS/TS | Python | ずれが出た操作 |
|---|---|---|---|---|
| 仕様どおり | `passed` | `passed` | `passed` | なし |
| 定員を超える | `failed` | `failed` | `failed` | `book` |
| 後に待った人を先に呼ぶ | `failed` | `failed` | `failed` | `cancel` |
| 二重の予約を断らない | `failed` | `failed` | `failed` | `book` |
| 元に戻した | `passed` | `passed` | `passed` | なし |

- 合格した回は、どれも100通りを再生した。
- 不合格の回は、どれもずれた操作と、仕様とコードの両方の状態を表示した。コンパイルの失敗や例外で不合格になった回はない。
- どの回も、Quint が手順を作った（`quint_calls` は Rust と JS/TS が1、Python が2）。
- `~/.sdd/quint` のファイルの一覧は、前後で同じだった。Quint の別の部品は取得されていない。
- ライブラリは一時的な場所に取得し、最後に消した。リポジトリの依存には足していない。

### ずれの表示

後に待った人を先に呼ぶコードでの表示の一部。

Rust:

```text
   Specification and implementation states diverge
   --- specification
   +++ implementation
        seats: [
            "b",
   -        "c",
   +        "d",
        ],
```

JS/TS:

```text
StateMismatchError: State mismatch at trace 0, step 20, action "cancel" (seed: 1)
Expected: {"seats":["b","c"],"waiting":["d"],"answer":"cancelled"}
Actual: {"seats":["b","d"],"waiting":["c"],"answer":"cancelled"}
```

Python:

```text
  state:  20 after action cancel(person='a')
  seats[1]: values differ
      expected: 'c'
      actual:   'd'
```

## 見本の設計書の検査

`quint-spec check` は、既定の範囲では `passed-simple` だった。完全な検査が5分で終わらず、簡易検査（最大20手、10,000通り）に代わったためである。範囲を狭めた `--full-steps 5` では `passed-full` だった。

## この結果から言えないこと

- 小さな見本1つの結果であり、大きなプログラムでも同じように動くとは言えない。
- 再生が試すのは、作られた手順だけである。合格しても、ずれがないことの証明にはならない。
- つなぎのコードが比べていない状態のずれは、見つからない。
- 時間、同時に起きる処理、外部のサービスを含むコードでは試していない。
- AI が手順を守って再生を書くかは、測っていない。
