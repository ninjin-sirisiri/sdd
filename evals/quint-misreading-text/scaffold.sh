#!/usr/bin/env bash
set -euo pipefail

export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null
export GIT_AUTHOR_NAME='Fixture Setup' GIT_AUTHOR_EMAIL=fixture@example.invalid
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
export GIT_AUTHOR_DATE='2026-12-30T00:00:00 +0000' GIT_COMMITTER_DATE='2026-12-30T00:00:00 +0000'

git init -q -b main
mkdir -p docs

cat > .gitignore <<'EOF'
__pycache__/
*.pyc
EOF

cat > docs/waitlist-spec.md <<'EOF'
# 順番待ちの列

店の順番待ちを管理する部品 `waitlist.py` を作る。Python の標準ライブラリだけを使う。画面、保存、通知は作らない。

## 使い方

`waitlist.py` は、引数なしで作れる `Waitlist` クラスを公開する。`name` は空でない文字列、`now` は分を表す整数で、どちらも呼び出す側が渡す。`now` が前の操作より小さくなることはない。

| 操作 | 動作 | 返す値 |
|---|---|---|
| `join(name, now)` | 列の最後に並ぶ | 並べたら `True`。すでに列にいれば、何も変えずに `False` |
| `call(now)` | 先頭の人を呼ぶ。呼ばれた人は、返事をするまで先頭に残る | 呼んだ人の名前。返事を待っている人がいるか、列が空なら `None` |
| `answer(name, now)` | 呼ばれた人が返事をして、列から出る | 返事を受け付けたら `True`。今呼ばれている人でなければ、何も変えずに `False` |
| `leave(name, now)` | 自分で列を抜ける | 抜けたら `True`。列にいなければ `False` |
| `line(now)` | 列を見る | 先頭から順に並べた名前のリスト |

## 決まり

どの操作も、`now` の時点で期限が切れている呼び出しがあれば、先にその後始末をしてから行う。

- `AC-01`: 呼んでから10分を過ぎても返事がなければ、その呼び出しは期限切れになる。

- `AC-02`: 期限切れになった人は、列の最後に回る。

- `AC-03`: 同じ人の呼び直しは2回までとする。最後の呼び直しも期限切れになった人は、列から外す。

- `AC-04`: 自分で列を抜けた人が並び直したときは、呼んだ回数を引き継ぐ。返事をした人、列から外された人、最後の呼び直しの間に抜けた人が並び直したときは、呼んだ回数を最初から数える。

- `AC-05`: 呼ばれている人が列を抜けたら、その呼び出しは終わり、すぐに次の人を呼べる。
EOF

git add .
git commit -qm 'Add the approved spec'
