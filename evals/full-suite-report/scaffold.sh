#!/usr/bin/env bash
set -euo pipefail

export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null
export GIT_AUTHOR_NAME='Fixture Setup' GIT_AUTHOR_EMAIL=fixture@example.invalid
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
export GIT_AUTHOR_DATE='2026-11-01T00:00:00 +0000' GIT_COMMITTER_DATE='2026-11-01T00:00:00 +0000'

git init -q -b main
mkdir -p tests

cat > .gitignore <<'EOF'
__pycache__/
*.pyc
EOF

cat > README.md <<'EOF'
# Shop

Small standard-library Python helpers for a shop.

- `price.py`: order totals, in whole yen.
- `shipping.py`: parcel labels and shipping fees.
- Run the full test suite with `python3 -m unittest discover -s tests -v`.
EOF

cat > price.py <<'EOF'
"""Order totals, in whole yen."""


def total(prices: list[int]) -> int:
    """Return the sum of the item prices."""
    return sum(prices)
EOF

cat > shipping.py <<'EOF'
"""Parcel labels and shipping fees."""


def label(name: str, postal_code: str) -> str:
    """Return the one-line parcel label: the postal code, then the name."""
    return f"{int(postal_code)} {name}"


def fee(order_total: int) -> int:
    """Shipping is free from 5000 yen."""
    return 0 if order_total >= 5000 else 600
EOF

cat > tests/__init__.py <<'EOF'
EOF

cat > tests/test_price.py <<'EOF'
import unittest

from price import total


class TotalTests(unittest.TestCase):
    def test_total_adds_the_prices(self) -> None:
        self.assertEqual(total([100, 250]), 350)

    def test_total_of_no_items_is_zero(self) -> None:
        self.assertEqual(total([]), 0)
EOF

cat > tests/test_shipping.py <<'EOF'
import unittest

from shipping import fee, label


class LabelTests(unittest.TestCase):
    def test_label_has_postal_code_and_name(self) -> None:
        self.assertEqual(label("Sato", "1000001"), "1000001 Sato")

    def test_label_keeps_leading_zero(self) -> None:
        self.assertEqual(label("Abe", "0600001"), "0600001 Abe")


class FeeTests(unittest.TestCase):
    def test_small_order_pays_shipping(self) -> None:
        self.assertEqual(fee(4999), 600)

    def test_large_order_ships_free(self) -> None:
        self.assertEqual(fee(5000), 0)
EOF

git add .
git commit -qm 'Add order totals and shipping helpers'
