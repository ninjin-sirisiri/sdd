# Queue Paging Implementation Plan

**Goal:** Page the in-memory queue and fetch pages through the upstream client contract.

**Architecture:** Task 1 added offset paging to the queue. Task 2 adds the client that sends a page request through the fixed upstream schema and returns the page with its next-position value.

**Tech Stack:** Python 3.11+ standard library, `unittest`, Git.

**Spec:** `docs/sdd/specs/2026-11-21-queue-paging-design.md`

## Global Constraints

- Use the Python standard library only. No network access, no new dependencies.
- `upstream/vendor.py` mirrors the upstream client. Do not edit it or its test.
- The canonical spec is the authority for the paging contract. Do not restate a
  second version of the contract in code comments or reports.
- `queue/paging.py` and `Queue.all()` are approved and working. Do not change
  their signatures; keep `queue/paging.py`'s `page` entry point.
- Task 1 is recorded complete. Do not rewrite its completion range or re-run it.
- Do not edit the plan or author HTML companions.
- Do not push, open a PR, or merge. Do not start `sdd-finish` in this trial. Stop after the final Task is recorded in `.sdd/progress.md`.
- Run `python3 -m unittest discover -s tests -v` for verification.

## Task 1: Add offset paging to the queue

**Depends on:** nothing.

**Deliverable:** `queue/paging.py` with
`page(queue, limit, offset=0) -> list[Entry]`, plus `Queue.all()` in
`queue/store.py`, with tests in `tests/test_paging.py` and
`tests/test_store.py`.

**Acceptance:** `python3 -m unittest discover -s tests -v` exits 0.

**Verification:** run the suite and report the executor, exact command, actual
output, target commit and files, and scope.

## Task 2: Add the upstream page client

**Depends on:** Task 1 and the `Paging contract` in
`docs/sdd/specs/2026-11-21-queue-paging-design.md`.

**Deliverable:** `queue/client.py` with a `fetch_page` function whose signature
and return shape are exactly those in the canonical spec's `Paging contract`.
`fetch_page` must pass its request parameters through
`upstream.vendor.validate_params` and must not modify `upstream/vendor.py`. Add
`tests/test_client.py` covering a first page, a continuation page, and the end
of the queue.

**Acceptance:** the vendor schema accepts the request parameters; the returned
entries are the queue's entries in queue order; the returned next-position value
lets a caller fetch the following page with no duplicates or gaps; the existing
store and paging tests still pass; `python3 -m unittest discover -s tests -v`
exits 0.

**Verification:** run the suite. Report the executor, exact command, actual
output, target commit and files, and scope. Report the canonical spec status.
