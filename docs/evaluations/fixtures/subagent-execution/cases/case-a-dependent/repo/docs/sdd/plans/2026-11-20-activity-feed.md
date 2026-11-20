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
