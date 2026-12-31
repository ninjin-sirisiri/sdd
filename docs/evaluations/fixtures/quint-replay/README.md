# 再生の見本

設計書の Quint を、Rust、JS/TS、Python の本物のコードで再生する見本。結果は `docs/evaluations/quint-replay.md` にある。

- `spec.md`: 予約機能の設計書。`booking.qnt` は、`quint-spec export` で作った写し
- `rust/`、`js/`、`python/`: 予約機能のコードと、つなぎのコード。環境変数 `REPLAY_DRIFT` に `capacity`、`order`、`twice` のどれかを入れると、対応する決まりを破る
- `verify.py`: 3言語を、仕様どおり、3つのずれ、元に戻した状態で再生する。ライブラリを一時的な場所に取得する

`REPLAY_DRIFT` は、ずれを見つけられるかを試すためのもので、製品のコードには入れない。
