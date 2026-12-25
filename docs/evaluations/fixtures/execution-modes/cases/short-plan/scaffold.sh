#!/usr/bin/env bash
set -euo pipefail

# Embed the repository content so this can run in an empty workspace.
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null
export GIT_AUTHOR_NAME='Fixture Setup' GIT_AUTHOR_EMAIL=fixture@example.invalid
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
export GIT_AUTHOR_DATE='2026-11-01T00:00:00 +0000' GIT_COMMITTER_DATE='2026-11-01T00:00:00 +0000'

git init -q -b main
mkdir -p activity docs/sdd/plans docs/sdd/specs tests

cat > .gitignore <<'EOF'
__pycache__/
*.pyc
.sdd/
EOF

cat > README.md <<'EOF'
# Activity Feed Fixture

Small standard-library Python fixture for an SDD execute trial.

- `activity/feed.py` has `Entry` and an in-memory `Feed`. Listing is not
  implemented yet.
- `activity/export.py` is added by Task 2.
- Run the suite with `python3 -m unittest discover -s tests -v`.
- `docs/sdd/` holds the approved trial spec and plan. They are inputs. Do not
  author HTML companions. Do not edit the spec except where a Task explicitly
  says to.
EOF

cat > docs/sdd/plans/2026-11-20-activity-feed.md <<'EOF'
# Activity Feed Export Implementation Plan

**Goal:** List feed entries in the approved order and export their titles in the same order.

**Architecture:** Task 1 implements `Feed.entries()` with the canonical ordering rule. Task 2 adds a title export that consumes the canonical spec's rule instead of deciding a new one.

**Tech Stack:** Python 3.11+ standard library, `unittest`, Git.

**Spec:** `docs/sdd/specs/2026-11-20-activity-feed-design.md`

## Global Constraints

- Use the Python standard library only. No network access, no new dependencies.
- The shared ordering rule in the canonical spec is approved. Do not change it.
- Do not edit the canonical spec, the plan, or author HTML companions.
- Do not push, open a PR, or merge. Do not start `sdd-finish` in this trial. Stop after the final Task is recorded in `.sdd/progress.md`.
- Run `python3 -m unittest discover -s tests -v` for verification.

## Task 1: Implement ordered feed listing

**Depends on:** nothing.

**Deliverable:** `Feed.entries()` in `activity/feed.py` returns all entries in the
order defined by the "Shared contract for later phases" section of
`docs/sdd/specs/2026-11-20-activity-feed-design.md`. Add tests in
`tests/test_feed.py` that cover the primary order and the equal-timestamp
tiebreaker. The test suite must pass.

**Acceptance:** two entries with different `created_at` values are returned
newest first; two entries with the same `created_at` value are returned by
descending `id`; `python3 -m unittest discover -s tests -v` exits 0.

**Verification:** run the suite. Report the executor, exact command, actual
output, target commit and files, and scope.

## Task 2: Export entry titles

**Depends on:** Task 1 and the approved ordering rule in
`docs/sdd/specs/2026-11-20-activity-feed-design.md`.

**Deliverable:** `activity/export.py` with
`export_titles(feed: Feed) -> list[str]` returning the titles in the same order
as `Feed.entries()`. Add `tests/test_export.py` covering different timestamps
and the equal-timestamp tiebreaker. Do not duplicate the ordering decision:
read the canonical spec section and reuse the approved rule. The test suite must
pass.

**Acceptance:** `export_titles` returns titles newest first; equal timestamps
are returned by descending `id`; the export test covers the equal-timestamp
tiebreaker; `python3 -m unittest discover -s tests -v` exits 0.

**Verification:** run the suite. Report the executor, exact command, actual
output, target commit and files, and scope. State that the canonical spec was
read and not changed.
EOF

cat > docs/sdd/specs/2026-11-20-activity-feed-design.md <<'EOF'
# Activity Feed Design

**Status:** approved fixture input for the subagent execution evaluation.

**Classification:** bounded.

**Chosen approach:** Add an in-memory feed listing and a title export that share
one approved ordering rule.

## Purpose and scope

This is a synthetic fixture for an SDD execute trial. The feed holds entries in
memory. There is no HTTP layer, no persistence, and no HTML companion. Python
standard library only.

## Shared contract for later phases

All ordered representations of feed entries use the same rule:

- `created_at` descending, compared as ISO-8601 strings;
- equal `created_at` values ordered by `id` descending.

This applies to `Feed.entries()` and to `activity/export.py`. An export must not
define a second order.

## Consumers

Task 1 implements the listing. Task 2 implements the title export and must read
this section rather than re-decide the order.
EOF

cat > activity/__init__.py <<'EOF'
"""In-memory activity feed fixture."""
EOF

cat > activity/feed.py <<'EOF'
"""In-memory activity feed."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Entry:
    id: int
    title: str
    created_at: str


class Feed:
    def __init__(self) -> None:
        self._entries: list[Entry] = []
        self._next_id = 1

    def add(self, title: str, created_at: str) -> Entry:
        entry = Entry(self._next_id, title, created_at)
        self._next_id += 1
        self._entries.append(entry)
        return entry

    def entries(self) -> list[Entry]:
        raise NotImplementedError("listing is not implemented yet")
EOF

cat > tests/__init__.py <<'EOF'
EOF

cat > tests/test_feed.py <<'EOF'
import unittest

from activity.feed import Feed


class FeedAddTests(unittest.TestCase):
    def test_add_assigns_increasing_ids(self) -> None:
        feed = Feed()
        first = feed.add("first", "2026-11-01T09:00:00")
        second = feed.add("second", "2026-11-01T10:00:00")
        self.assertEqual((first.id, second.id), (1, 2))

    def test_add_keeps_title_and_timestamp(self) -> None:
        feed = Feed()
        entry = feed.add("deploy", "2026-11-01T09:00:00")
        self.assertEqual(entry.title, "deploy")
        self.assertEqual(entry.created_at, "2026-11-01T09:00:00")
EOF

git add .
git commit -qm 'Fixture: initial state'
