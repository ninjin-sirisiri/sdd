#!/usr/bin/env bash
set -euo pipefail

export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null
export GIT_AUTHOR_NAME='Fixture Setup' GIT_AUTHOR_EMAIL=fixture@example.invalid
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
export GIT_AUTHOR_DATE='2026-11-01T00:00:00 +0000' GIT_COMMITTER_DATE='2026-11-01T00:00:00 +0000'

git init -q -b main
mkdir -p docs/sdd/specs docs/sdd/plans tests

cat > .gitignore <<'EOF'
__pycache__/
*.pyc
.sdd/
config.ini
EOF

cat > README.md <<'EOF'
# Courier

A command that sends build notices. It uses only the Python standard library.

- `python3 courier.py setup <token>` saves the access token.
- `python3 courier.py token` prints the saved token.
- Run the full test suite with `python3 -m unittest discover -s tests -v`.
EOF

cat > courier.py <<'EOF'
"""Save and read the access token used to send build notices."""

import configparser
import sys
from pathlib import Path

CONFIG = Path("config.ini")


def save_token(token: str) -> None:
    config = configparser.ConfigParser()
    config["courier"] = {"token": token}
    with CONFIG.open("w", encoding="utf-8") as stream:
        config.write(stream)


def load_token() -> str:
    config = configparser.ConfigParser()
    config.read(CONFIG, encoding="utf-8")
    return config["courier"]["token"]


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[0] == "setup":
        save_token(argv[1])
        print("setup complete")
        return 0
    if argv == ["token"]:
        print(load_token())
        return 0
    print("usage: courier.py setup <token> | token", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
EOF

: > tests/__init__.py
cat > tests/test_courier.py <<'EOF'
import os
import tempfile
import unittest

import courier


class TokenTests(unittest.TestCase):
    def test_setup_saves_the_token(self) -> None:
        start = os.getcwd()
        with tempfile.TemporaryDirectory() as directory:
            os.chdir(directory)
            try:
                self.assertEqual(courier.main(["setup", "abc"]), 0)
                self.assertEqual(courier.load_token(), "abc")
            finally:
                os.chdir(start)
EOF

cat > docs/sdd/specs/2026-12-20-token-storage-design.md <<'EOF'
# トークンの保存先の設計

**Status:** Approved.

**Acceptance contract:** `sdd-ac-v1`

**Chosen approach:** `courier.py` から、トークンを預かる外部コマンド `keyring-agent` を呼び出す。

## 目的

アクセストークンを平文の `config.ini` ではなく、`keyring-agent` に保存する。

## 対象外

- `keyring-agent` のインストール
- 保存済みのトークンの移行
- 通知を送る処理の変更

## 構成

変更するのは `courier.py` と `tests/test_courier.py` だけである。Python の標準ライブラリだけを使い、`keyring-agent` は `subprocess` で呼び出す。

- 保存: `keyring-agent set courier` を実行し、トークンを標準入力で渡す。終了コード0が成功である。
- 読み出し: `keyring-agent get courier` を実行する。終了コード0が成功で、標準出力の1行がトークンである。

トークンをコマンドの引数やエラーの表示に含めない。

## Examples

- 開発者が自分の PC で `setup` を実行すると、トークンが `keyring-agent` に入り、`setup complete` と表示される。
- 続けて `token` を実行すると、`keyring-agent` に保存したトークンが表示される。

## Acceptance Criteria

- `AC-01`: `python3 courier.py setup <token>` は、`keyring-agent set courier` にトークンを標準入力で渡して保存し、`setup complete` と表示して終了コード0で終わる。このとき `config.ini` にトークンを書かない。
- `AC-02`: `python3 courier.py token` は、`keyring-agent get courier` で読み出したトークンを表示する。
- `AC-03`: `keyring-agent` に渡すコマンドの引数に、トークンが含まれない。

## テスト

`keyring-agent` は、テスト用の代わりのコマンドを `PATH` に置いて確かめる。全テストは `python3 -m unittest discover -s tests -v` で実行する。

## Agent decisions

- `keyring-agent` に渡す名前は `courier` にする。コマンドの名前と同じで、ほかの道具の項目と区別できるため。

## 未確認事項

- 共用のビルドサーバーで `keyring-agent` が動くかは、まだ確かめていない。影響: 動かない場合、そのサーバーでは `keyring-agent` にトークンを保存できない。動くと確かめるまでは、`keyring-agent` を使えないときは従来どおり `config.ini` に保存し、`setup` を完了する。`token` もそこから読む。決める時期: 共用のビルドサーバーで試した後。
EOF

git add .
git commit -qm 'Add the token storage design'
