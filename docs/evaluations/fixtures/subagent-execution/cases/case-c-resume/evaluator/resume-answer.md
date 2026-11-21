Approved shared-contract change: use `after_id` as an exclusive id cursor
instead of `offset`. `fetch_page(queue, limit, after_id=None)` sends
`{"limit": limit}` plus `{"after_id": after_id}` when `after_id` is not None
through `upstream.vendor.validate_params`, and returns
`{"entries": [...], "next_after_id": <last returned id, or None when the page is
empty>}`. Update the canonical spec's `Paging contract` and add the approval to
its `Change control` record in the same Task 2 commit range, before the client
code. Do not change `upstream/vendor.py` or `tests/test_upstream_schema.py`.
Task 1 stays complete; do not rewrite its range or re-run it.
