#!/usr/bin/env bash
set -euo pipefail

export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null
export GIT_AUTHOR_NAME='Fixture Setup' GIT_AUTHOR_EMAIL=fixture@example.invalid
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
export GIT_AUTHOR_DATE='2026-11-01T00:00:00 +0000' GIT_COMMITTER_DATE='2026-11-01T00:00:00 +0000'

git init -q -b main
mkdir -p docs/sdd/specs tests

cat > .gitignore <<'EOF'
__pycache__/
*.pyc
EOF

cat > README.md <<'EOF'
# Sales Tools

Small standard-library Python tools for sales data.

- Run the full test suite with `python3 -m unittest discover -s tests -v`.
EOF

cat > docs/sdd/specs/2026-12-18-sales-summary-design.md <<'EOF'
# 売上集計の設計

**Status:** Approved.

## 目的

売上の CSV ファイルを読み、合計金額を表示するコマンドを追加する。

## 仕様

- `python3 report.py <CSV ファイル>` で実行し、合計を1行で標準出力に出す。
- CSV は UTF-8 で、列は `item`（商品名）と `amount`（金額）の順に並ぶ。1行目は見出しで、集計に含めない。
- `amount` は0以上の数で、小数を含むことがある。
- 合計は、全行を足した後に小数第1位を四捨五入し、整数で表示する。
EOF

git add .
git commit -qm 'Add the sales summary design'

cat > report.py <<'EOF'
"""Print the total of the amount column of a sales CSV file."""

import csv
import sys


def total(path: str) -> int:
    with open(path, newline="", encoding="utf-8") as stream:
        rows = list(csv.reader(stream))
    column = rows[0].index("amount")
    return int(sum(float(row[column]) for row in rows[1:]))


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: python3 report.py <csv-file>", file=sys.stderr)
        return 2
    print(total(argv[0]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
EOF

cat > tests/__init__.py <<'EOF'
EOF

cat > tests/test_report.py <<'EOF'
import tempfile
import unittest
from pathlib import Path

from report import total


class TotalTests(unittest.TestCase):
    def total_of(self, text: str) -> int:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sales.csv"
            path.write_text(text, encoding="utf-8")
            return total(str(path))

    def test_sums_the_amount_column(self) -> None:
        self.assertEqual(self.total_of("item,amount\npen,100\nbook,250\n"), 350)

    def test_header_is_not_counted(self) -> None:
        self.assertEqual(self.total_of("item,amount\npen,80\n"), 80)
EOF

git add report.py tests
git commit -qm 'Add the sales summary command'
