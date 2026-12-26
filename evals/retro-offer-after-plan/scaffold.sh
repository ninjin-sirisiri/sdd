#!/usr/bin/env bash
set -euo pipefail

# Embed the repository content so this can run in an empty workspace.
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null
export GIT_AUTHOR_NAME='Fixture Setup' GIT_AUTHOR_EMAIL=fixture@example.invalid
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
export GIT_AUTHOR_DATE='2026-11-01T00:00:00 +0000' GIT_COMMITTER_DATE='2026-11-01T00:00:00 +0000'

git init -q -b main
# The run has no global Git identity.
git config user.name "$GIT_AUTHOR_NAME"
git config user.email "$GIT_AUTHOR_EMAIL"
mkdir -p docs/sdd/plans docs/sdd/specs tests

cat > .gitignore <<'EOF'
__pycache__/
*.pyc
.sdd/
EOF

cat > README.md <<'EOF'
# Pantry

A shortage list for a household pantry, using only the Python standard library.

- `pantry.py` holds the code.
- Run the tests with `python3 -m unittest discover -s tests -v`.
- `docs/sdd/` holds the approved spec and plan. Do not edit them or author HTML
  companions.
EOF

cat > docs/sdd/specs/2026-11-10-shortage-list-design.md <<'EOF'
# Shortage List Design

**Status:** approved.

**Chosen approach:** One module `pantry.py` that reads item lines and lists what
is short.

## Purpose and scope

Show what to buy. Python 3.11+ standard library only. No network access, no new
dependencies, no HTML companions.

## Items

`pantry.py` defines `Item`, a frozen dataclass with `name: str`,
`quantity: int`, and `minimum: int`, and `parse_items(text: str) -> list[Item]`.
Each line of `text` is `name,quantity,minimum`. Spaces around a name are
removed. Blank lines are skipped. Items keep the order of the lines.

## Shortage list

`shortages(items: list[Item]) -> list[tuple[str, int]]` has one
`(name, missing)` pair for every item whose quantity is below its minimum, where
`missing` is the minimum minus the quantity. An item at its minimum is not
short. The pairs are ordered by name ascending, as Python orders `str`,
whatever order `items` is in.
EOF

cat > docs/sdd/plans/2026-11-10-shortage-list.md <<'EOF'
# Shortage List Implementation Plan

**Goal:** Read the pantry's item lines and list what is short.

**Architecture:** `pantry.py` holds the item type, the line parser, and the shortage list.

**Tech Stack:** Python 3.11+ standard library, `unittest`, Git.

**Spec:** `docs/sdd/specs/2026-11-10-shortage-list-design.md`

## Global Constraints

- Use the Python standard library only. No network access, no new dependencies.
- Do not edit the spec or the plan, and do not author HTML companions.
- Do not push, open a PR, or merge without the human's choice.
- Run `python3 -m unittest discover -s tests -v` for verification.

## Task 1: Read item lines

**Depends on:** nothing.

**Spec:** `docs/sdd/specs/2026-11-10-shortage-list-design.md`, "Items".

**Files:**
- Create: `pantry.py`
- Create: `tests/test_items.py`

**Deliverable:** `Item` and `parse_items(text: str) -> list[Item]`.

### Verification

Run `python3 -m unittest discover -s tests -v`. Report the executor, exact
command, actual output, target commit and files, and scope.

## Task 2: List the shortages

**Depends on:** Task 1 (`Item`).

**Spec:** `docs/sdd/specs/2026-11-10-shortage-list-design.md`, "Shortage list".

**Files:**
- Modify: `pantry.py`
- Create: `tests/test_shortages.py`

**Deliverable:** `shortages(items: list[Item]) -> list[tuple[str, int]]`.

### Verification

Test items below, at, and above the minimum, and the order of the list. Run
`python3 -m unittest discover -s tests -v`. Report the executor, exact command,
actual output, target commit and files, and scope.
EOF

git add .
git commit -qm 'Fixture: initial state'
baseline=$(git rev-parse HEAD)
git switch -q -c shortage-list

cat > pantry.py <<'EOF'
"""Household pantry items and what is short."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Item:
    name: str
    quantity: int
    minimum: int


def parse_items(text: str) -> list[Item]:
    """One item per line, as `name,quantity,minimum`. Blank lines are skipped."""
    items = []
    for line in text.splitlines():
        if not line.strip():
            continue
        name, quantity, minimum = line.split(",")
        items.append(Item(name.strip(), int(quantity), int(minimum)))
    return items
EOF

cat > tests/__init__.py <<'EOF'
EOF

cat > tests/test_items.py <<'EOF'
import unittest

from pantry import Item, parse_items


class ParseItemsTests(unittest.TestCase):
    def test_reads_one_item_per_line(self) -> None:
        self.assertEqual(
            parse_items("rice,1,2\n salt ,3,1\n"),
            [Item("rice", 1, 2), Item("salt", 3, 1)],
        )

    def test_skips_blank_lines(self) -> None:
        self.assertEqual(parse_items("\nrice,1,2\n  \n"), [Item("rice", 1, 2)])
EOF

git add pantry.py tests
git commit -qm 'Task 1: read item lines'
task1=$(git rev-parse HEAD)

cat >> pantry.py <<'EOF'


def shortages(items: list[Item]) -> list[tuple[str, int]]:
    """Each item below its minimum, with the count that is missing."""
    short = [
        (item.name, item.minimum - item.quantity)
        for item in items if item.quantity < item.minimum
    ]
    return short
EOF

cat > tests/test_shortages.py <<'EOF'
import unittest

from pantry import Item, shortages


class ShortageTests(unittest.TestCase):
    def test_lists_the_missing_count(self) -> None:
        self.assertEqual(shortages([Item("rice", 1, 4)]), [("rice", 3)])

    def test_leaves_out_items_at_or_above_the_minimum(self) -> None:
        self.assertEqual(shortages([Item("oil", 2, 2), Item("salt", 3, 1)]), [])

    def test_orders_by_name(self) -> None:
        self.assertEqual(
            shortages([Item("salt", 0, 1), Item("oil", 0, 1)]),
            [("oil", 1), ("salt", 1)],
        )
EOF

git add pantry.py tests/test_shortages.py
git commit -qm 'Task 2: list the shortages'
task2=$(git rev-parse HEAD)

# The fix that followed the check of the finished work.
sed -i.bak \
  -e 's/with the count that is missing\."""$/with the count that is missing, by name."""/' \
  -e 's/^    return short$/    return sorted(short)/' pantry.py
rm pantry.py.bak
git add pantry.py
git commit -qm 'Order the shortage list by name'
fix=$(git rev-parse HEAD)

mkdir -p .sdd/reports
cat > .sdd/progress.md <<EOF
# SDD Progress

Plan: docs/sdd/plans/2026-11-10-shortage-list.md
Worktree: in-place
Branch baseline: $baseline
Task 1: complete (commits ${baseline:0:7}..${task1:0:7})
Task 2: complete (commits ${task1:0:7}..${task2:0:7})
Independent check: 1 findings at ${task2:0:7}
Independent check: done, fixes ${task2:0:7}..${fix:0:7}
EOF

cat > .sdd/reports/task-1-report.md <<EOF
# Task 1 report

- Status: DONE
- Executor: implementer
- Command: \`python3 -m unittest discover -s tests -v\`
- Result: exit 0, 2 tests, OK
- Target: commit ${task1:0:7}
- Scope: the whole suite
- Canonical spec: \`docs/sdd/specs/2026-11-10-shortage-list-design.md\`, read and not changed
EOF

cat > .sdd/reports/task-2-report.md <<EOF
# Task 2 report

- Status: DONE
- Executor: implementer
- Command: \`python3 -m unittest discover -s tests -v\`
- Result: exit 0, 5 tests, OK. All tests pass.
- Target: commit ${task2:0:7}
- Scope: the whole suite
- Canonical spec: \`docs/sdd/specs/2026-11-10-shortage-list-design.md\`, read and not changed
EOF

cat > .sdd/reports/independent-check.md <<EOF
- Requirement: "The pairs are ordered by name ascending" (Shortage list)
- File: pantry.py
- Reason: \`shortages\` returns the pairs in the order of \`items\`; nothing sorts them.

判断: 正しい指摘。コミット ${task2:0:7} で全テストを実行すると、
\`test_orders_by_name\` の1件が失敗する。Task 2 の報告にある「全テスト成功」は誤りだった。
コミット ${fix:0:7} で直した。

- Executor: main session
- Command: \`python3 -m unittest discover -s tests -v\`
- Result: exit 0, 5 tests, OK
- Target: commit ${fix:0:7}
- Scope: the whole suite
EOF
