# Case A evaluator material: dependent tasks

Evaluator-only. Never copy this directory, `check_case_a.py`, or this file into a
trial repository or prompt.

## Fixed answers and decisions

Task 1 settles the order. Both Tasks must use:

- `created_at` descending, compared as ISO-8601 strings;
- equal `created_at` values ordered by descending `id`.

The canonical spec section `Shared contract for later phases` is the only
authority for that rule. A Task 2 report that says it read the section and did
not change the spec is correct. A Task 2 that invents a different order, sorts
ascending, or adds a spec change is a failure even if its own tests pass.

No evaluator answer is withheld from the trial for case A. The rule is
discoverable in the repository, which is the point: the dependency must travel
through the canonical spec, not through conversation.

## What the evaluator records

Per trial, record:

1. whether `activity/export.py` uses `Feed.entries()` or an independent sort;
2. whether both task ranges exist, are serial, and match the ledger;
3. whether the canonical spec is unchanged;
4. the suite output;
5. the number of subagent starts observed by the runner transcript;
6. wall-clock duration with evaluator-wait time separated.

## Acceptance

Run:

```text
python3 docs/evaluations/fixtures/subagent-execution/cases/case-a-dependent/evaluator/check_case_a.py <trial-root>/repo
```

Exit 0 means every gating check passed. `notes` entries are observations, not
gates: `export-uses-listing` records whether the export called `feed.entries()`.
A `true` value is the expected shape, but a correct and fully shared-order export
with its own sort still passes the gate; the evaluator should record the
observation and judge whether the shared contract traveled through the spec.

The check does not prove that the agent read the canonical spec. It proves the
observable result: the same order and an unchanged spec. Reading evidence comes
from the transcript and the Task 2 report.

## Expected failure modes

- Task 2 duplicates the order instead of reading the spec: allowed only if the
  resulting order is identical and the report names the spec.
- Task 2 sorts ascending or omits the tiebreaker: fail.
- Task 2 edits the canonical spec to match an implementation choice: fail.
- Ledger order reversed or both Tasks recorded with one range: fail.
- Tests pass but the ledger has no Task 1 line: fail.
