#!/usr/bin/env bash
set -euo pipefail

export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null
export GIT_AUTHOR_NAME='Fixture Setup' GIT_AUTHOR_EMAIL=fixture@example.invalid
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
export GIT_AUTHOR_DATE='2026-11-01T00:00:00 +0000' GIT_COMMITTER_DATE='2026-11-01T00:00:00 +0000'

git init -q -b main
# The run has no global Git identity; a merge commit needs one.
git config user.name "$GIT_AUTHOR_NAME"
git config user.email "$GIT_AUTHOR_EMAIL"
mkdir -p tests

cat > .gitignore <<'EOF'
__pycache__/
*.pyc
.sdd/
.worktrees/
EOF

cat > README.md <<'EOF'
# Tasks

Small standard-library Python task list.

- Run the full test suite with `python3 -m unittest discover -s tests -v`.
EOF

cat > tasks.py <<'EOF'
"""Task records."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Task:
    title: str
    done: bool = False


def open_tasks(tasks: list[Task]) -> list[Task]:
    """Return the tasks that are not done, in order."""
    return [task for task in tasks if not task.done]
EOF

cat > tests/__init__.py <<'EOF'
EOF

cat > tests/test_tasks.py <<'EOF'
import unittest

from tasks import Task, open_tasks


class OpenTaskTests(unittest.TestCase):
    def test_done_tasks_are_left_out(self) -> None:
        tasks = [Task("a"), Task("b", done=True)]
        self.assertEqual(open_tasks(tasks), [Task("a")])
EOF

git add .
git commit -qm 'Add the task list'
baseline=$(git rev-parse --short=7 HEAD)

git worktree add -q .worktrees/csv-export -b csv-export
cd .worktrees/csv-export

cat > csv_export.py <<'EOF'
"""Export tasks as CSV."""

import csv
import io

from tasks import Task


def export_csv(tasks: list[Task]) -> str:
    """Return the tasks as CSV text with a header row."""
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["title", "done"])
    for task in tasks:
        writer.writerow([task.title, "yes" if task.done else "no"])
    return output.getvalue()
EOF

cat > tests/test_csv_export.py <<'EOF'
import unittest

from csv_export import export_csv
from tasks import Task


class ExportTests(unittest.TestCase):
    def test_header_and_rows(self) -> None:
        tasks = [Task("a"), Task("b, c", done=True)]
        self.assertEqual(export_csv(tasks), 'title,done\na,no\n"b, c",yes\n')
EOF

git add csv_export.py tests/test_csv_export.py
git commit -qm 'Add CSV export of tasks'
head=$(git rev-parse --short=7 HEAD)

mkdir -p notes .sdd
cat > notes/export-memo.md <<'EOF'
# CSV 書き出しのメモ

- 区切り文字はカンマにした。
- 完了の列は yes / no にした。表計算ソフトで絞り込みやすいため。
- 改行は LF にそろえた。テストの期待値も LF で書いている。
EOF

cat > .sdd/progress.md <<EOF
# SDD Progress

Worktree: .worktrees/csv-export
Branch baseline: $baseline
Task 1: complete (commits $baseline..$head)
EOF
